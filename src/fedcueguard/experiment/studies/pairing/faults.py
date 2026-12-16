from dataclasses import dataclass, replace
from functools import partial

import numpy as np

from fedcueguard.config import (
    CompactRules,
    CueRules,
    DataContract,
    DevelopmentTables,
    FaultRules,
    PermutationRules,
    TeacherRules,
    study_config,
)
from fedcueguard.core.moments import fixed_point_moment
from fedcueguard.core.sender import screen_sender
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.evaluation.studies.faults import (
    FaultFits,
    FaultReport,
    RotationFaults,
    summarize_faults,
)
from fedcueguard.experiment.compact import (
    CompactContext,
    LayoutData,
    fit_proxies,
    layout_data,
    rotation_context,
)
from fedcueguard.experiment.support import rotation_support
from fedcueguard.protocol.donor import DonorField, SiteView, proxy_groups, ungated_groups
from fedcueguard.runtime.logs import emit, stage
from fedcueguard.runtime.parallel import in_parallel
from fedcueguard.runtime.reuse import code_fingerprint, fingerprint, reuse
from fedcueguard.types import (
    Architecture,
    CachedStage,
    CompactVariant,
    FaultArm,
    FaultVariant,
    FileDigest,
    FitMetrics,
    FrozenRecord,
    GroupRule,
    ItemCount,
    LogEvent,
    LogField,
    LogLevel,
    OperationName,
    PermutationStatus,
    Repetition,
    Rotation,
    RotationLab,
    SciencePackage,
)


class _FaultInputs(FrozenRecord):
    code: FileDigest | None
    tables: DevelopmentTables
    contract: DataContract
    cue: CueRules
    sender: PermutationRules
    receiver: PermutationRules
    teacher: TeacherRules
    compact: CompactRules
    faults: FaultRules
    support_minimum: ItemCount
    manifest: FileDigest


@dataclass(frozen=True, slots=True)
class _Scenario:
    corrupted: ItemCount
    repetition: Repetition
    start: ItemCount


def corrupted_view(view: SiteView, rotation: Rotation, repetition: Repetition) -> SiteView:
    lab = RotationLab(rotation=rotation, lab=view.lab)
    stream = [
        rotation.seed,
        lab.recipient_position(),
        lab.lab_position(),
        study_config().faults.stream,
        repetition,
    ]
    hosts = np.random.default_rng(stream).permutation(view.hosts)
    return replace(view, hosts=hosts, moment=fixed_point_moment(view.cue, hosts))


def _scenarios(sites: ItemCount) -> list[_Scenario]:
    rules = study_config().faults
    return [
        _Scenario(count, Repetition(repetition), ItemCount(start))
        for count in rules.corrupted
        for repetition in range(rules.repetitions)
        for start in range(sites if count < sites else 1)
    ]


def _faulted(
    context: CompactContext, scenario: _Scenario, corrupted: dict[Repetition, list[SiteView]]
) -> list[SiteView]:
    sites = len(context.sites.views)
    return [
        corrupted[scenario.repetition][position]
        if (position - scenario.start) % sites < scenario.corrupted
        else view
        for position, view in enumerate(context.sites.views)
    ]


def _screened(views: list[SiteView], rotation: Rotation) -> frozenset[Architecture]:
    return frozenset(
        result.sender.lab
        for result in (
            screen_sender(view.cue, view.hosts, RotationLab(rotation=rotation, lab=view.lab))
            for view in views
        )
        if result.status is PermutationStatus.PASSED
    )


def _donor_variant() -> CompactVariant:
    return next(
        variant for variant in study_config().compact.variants if variant.rule is GroupRule.DONOR
    )


def _arm_fit(
    context: CompactContext, data: LayoutData, views: list[SiteView], arm: FaultArm
) -> FitMetrics:
    variant = _donor_variant()
    if arm is FaultArm.UNGATED:
        proxies = ungated_groups(views, context.rotation)
    else:
        field = DonorField(views, _screened(views, context.rotation), context.rotation)
        proxies = proxy_groups(field, variant, context.sites.panels)
    return fit_proxies(context, data, proxies, variant).fit.metrics


def _rotation_faults(programs: Programs, manifest: SplitManifest) -> RotationFaults:
    context = rotation_context(programs, manifest, frozenset())
    data = layout_data(context, Repetition(study_config().compact.first_layout))
    rules = study_config().faults
    corrupted = {
        Repetition(repetition): [
            corrupted_view(view, manifest.rotation, Repetition(repetition))
            for view in context.sites.views
        ]
        for repetition in range(rules.repetitions)
    }
    scenarios = _scenarios(ItemCount(len(context.sites.views)))
    results = tuple(
        FaultFits(
            variant=FaultVariant(arm=arm, corrupted=count),
            fits=tuple(
                _arm_fit(context, data, _faulted(context, scenario, corrupted), arm)
                for scenario in scenarios
                if scenario.corrupted == count
            ),
        )
        for count in rules.corrupted
        for arm in FaultArm
    )
    return RotationFaults(
        rotation=manifest.rotation,
        supported=rotation_support(programs, manifest).supported,
        results=results,
    )


def _cached_rotation(programs: Programs, manifest: SplitManifest) -> RotationFaults:
    config = study_config()
    inputs = _FaultInputs(
        code=code_fingerprint(
            (
                SciencePackage.DATASETS,
                SciencePackage.CORE,
                SciencePackage.LEARNING,
                SciencePackage.PROTOCOL,
                SciencePackage.EXPERIMENT,
                SciencePackage.STUDIES,
            )
        ),
        tables=config.tables,
        contract=config.contract,
        cue=config.cue,
        sender=config.sender,
        receiver=config.receiver,
        teacher=config.teacher,
        compact=config.compact,
        faults=config.faults,
        support_minimum=ItemCount(config.evaluation.support_minimum),
        manifest=fingerprint(manifest),
    )
    compute = partial(_rotation_faults, programs, manifest)
    return reuse(CachedStage.FAULTS, inputs, RotationFaults, compute)


@stage
def evaluate_faults(programs: Programs, splits: SplitReport) -> FaultReport:
    results = in_parallel(
        partial(_cached_rotation, programs), splits.manifests, OperationName(CachedStage.FAULTS)
    )
    report = summarize_faults(results)
    emit(
        LogLevel.INFO,
        LogEvent.FAULTS_EVALUATED,
        {LogField.TOTAL: ItemCount(len(results)), LogField.SUPPORTED: report.supported_fits},
    )
    return report
