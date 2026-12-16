from collections.abc import Mapping
from functools import partial
from importlib.metadata import version

import numpy as np

from fedcueguard.config import (
    CompactRules,
    CueRules,
    DataContract,
    DevelopmentTables,
    FaultRules,
    ForestRules,
    PermutationRules,
    TeacherRules,
    study_config,
)
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.evaluation.studies.pairing.guards import (
    GuardCondition,
    GuardReport,
    RotationGuards,
    summarize_guards,
)
from fedcueguard.experiment.compact import CompactContext, rotation_context
from fedcueguard.experiment.studies.pairing.arms import (
    GuardSetting,
    damaged_labs,
    guard_arms,
)
from fedcueguard.experiment.studies.pairing.faults import corrupted_view
from fedcueguard.experiment.support import measure, rotation_support
from fedcueguard.learning.forest import forest_scores
from fedcueguard.protocol.donor import SiteView
from fedcueguard.runtime.logs import emit, stage
from fedcueguard.runtime.parallel import in_parallel
from fedcueguard.runtime.reuse import code_fingerprint, fingerprint, reuse
from fedcueguard.types import (
    Architecture,
    CachedStage,
    FileDigest,
    FitMemo,
    FitMetrics,
    FrozenRecord,
    GuardFault,
    ItemCount,
    Library,
    LibraryVersion,
    LogEvent,
    LogField,
    LogLevel,
    OperationName,
    Repetition,
    RotationLab,
    SciencePackage,
    TargetValue,
)


class _GuardInputs(FrozenRecord):
    code: FileDigest | None
    learner: LibraryVersion
    tables: DevelopmentTables
    contract: DataContract
    cue: CueRules
    sender: PermutationRules
    receiver: PermutationRules
    teacher: TeacherRules
    forest: ForestRules
    compact: CompactRules
    faults: FaultRules
    support_minimum: ItemCount
    manifest: FileDigest


def _metrics(
    context: CompactContext, lab: Architecture, target: tuple[TargetValue, ...], memo: FitMemo
) -> FitMetrics:
    if (lab, target) not in memo:
        position = [view.lab for view in context.sites.views].index(lab)
        matrix = forest_scores(
            context.sites.panels[position],
            np.array(target, dtype=np.float64),
            context.held.windows,
            RotationLab(rotation=context.rotation, lab=lab),
        )
        scores = np.asarray(matrix.take(0, axis=0), dtype=np.float64)
        memo[(lab, target)] = measure(context.held, scores)[0]
    return memo[(lab, target)]


def _condition(
    context: CompactContext,
    setting: GuardSetting,
    views: Mapping[Architecture, SiteView],
    memo: FitMemo,
) -> GuardCondition:
    arms = guard_arms(setting, views, context.rotation)
    lab = setting.provider.lab
    return GuardCondition(
        provider=lab,
        fault=setting.fault,
        repetition=setting.repetition,
        planned=tuple(peer.lab for peer in setting.peers),
        senders=tuple(peer.lab for peer in arms.senders),
        source=arms.source,
        payload=arms.payload,
        metrics={arm: _metrics(context, lab, target, memo) for arm, target in arms.targets.items()},
    )


def _settings(context: CompactContext) -> list[GuardSetting]:
    repetitions = study_config().faults.repetitions
    settings: list[GuardSetting] = []
    for provider in context.sites.views:
        others = sorted(
            (view for view in context.sites.views if view.lab is not provider.lab),
            key=lambda view: -view.cue.size,
        )
        peers = (others[0], others[1])
        for fault in GuardFault:
            count = 1 if fault is GuardFault.CLEAN else repetitions
            settings.extend(
                GuardSetting(provider, peers, fault, Repetition(repetition))
                for repetition in range(count)
            )
    return settings


def _views(context: CompactContext, setting: GuardSetting) -> dict[Architecture, SiteView]:
    damaged = damaged_labs(setting)
    return {
        view.lab: corrupted_view(view, context.rotation, setting.repetition)
        if view.lab in damaged
        else view
        for view in context.sites.views
    }


def _rotation_guards(programs: Programs, manifest: SplitManifest) -> RotationGuards:
    context = rotation_context(programs, manifest, frozenset())
    memo: FitMemo = {}
    conditions = tuple(
        _condition(context, setting, _views(context, setting), memo)
        for setting in _settings(context)
    )
    return RotationGuards(
        rotation=manifest.rotation,
        supported=rotation_support(programs, manifest).supported,
        conditions=conditions,
    )


def _cached_rotation(programs: Programs, manifest: SplitManifest) -> RotationGuards:
    config = study_config()
    inputs = _GuardInputs(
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
        learner=LibraryVersion(version(Library.SCIKIT_LEARN)),
        tables=config.tables,
        contract=config.contract,
        cue=config.cue,
        sender=config.sender,
        receiver=config.receiver,
        teacher=config.teacher,
        forest=config.forest,
        compact=config.compact,
        faults=config.faults,
        support_minimum=ItemCount(config.evaluation.support_minimum),
        manifest=fingerprint(manifest),
    )
    compute = partial(_rotation_guards, programs, manifest)
    return reuse(CachedStage.GUARDS, inputs, RotationGuards, compute)


@stage
def evaluate_guards(programs: Programs, splits: SplitReport) -> GuardReport:
    results = in_parallel(
        partial(_cached_rotation, programs), splits.manifests, OperationName(CachedStage.GUARDS)
    )
    report = summarize_guards(results)
    emit(
        LogLevel.INFO,
        LogEvent.GUARDS_EVALUATED,
        {LogField.TOTAL: ItemCount(len(results)), LogField.SUPPORTED: report.supported_fits},
    )
    return report
