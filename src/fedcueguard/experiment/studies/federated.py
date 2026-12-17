from dataclasses import dataclass
from functools import partial
from importlib.metadata import version

import numpy as np

from fedcueguard.config import (
    CompactRules,
    CueRules,
    DataContract,
    DevelopmentTables,
    ForestRules,
    MatchedRules,
    study_config,
)
from fedcueguard.core.federated import (
    DesignMap,
    Equations,
    Fleet,
    build_fleet,
    design_matrix,
    federated_average,
    fit_design,
    local_exact,
    personalized,
    shared_exact,
    site_equations,
)
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.evaluation.studies.federated import (
    FederatedFits,
    FederatedReport,
    RotationFederated,
    summarize_federated,
)
from fedcueguard.experiment.screen import site_cue
from fedcueguard.experiment.studies.targets import cue_target, site_target
from fedcueguard.experiment.support import (
    HeldOut,
    Sites,
    held_out,
    measure,
    rotation_support,
    training_sites,
)
from fedcueguard.protocol.donor import DonorField
from fedcueguard.runtime.logs import emit, stage
from fedcueguard.runtime.parallel import in_parallel
from fedcueguard.runtime.reuse import code_fingerprint, fingerprint, reuse
from fedcueguard.types import (
    CachedStage,
    FederatedVariant,
    FileDigest,
    FitMetrics,
    FloatMatrix,
    FrozenRecord,
    ItemCount,
    Learner,
    Library,
    LibraryVersion,
    LogEvent,
    LogField,
    LogLevel,
    OperationName,
    SciencePackage,
    SiteIndex,
    SplitRole,
    TeachingRule,
)


class _FederatedInputs(FrozenRecord):
    code: FileDigest | None
    learner: LibraryVersion
    tables: DevelopmentTables
    contract: DataContract
    cue: CueRules
    forest: ForestRules
    compact: CompactRules
    matched: MatchedRules
    support_minimum: ItemCount
    manifest: FileDigest


def _site_equations(
    sites: Sites, design: DesignMap, field: DonorField
) -> tuple[list[Equations], Fleet]:
    rules = study_config().matched.rules
    equations = [
        site_equations(
            design_matrix(design, panel.windows),
            panel.lengths,
            np.column_stack([site_target(field, SiteIndex(index), rule) for rule in rules]),
        )
        for index, panel in enumerate(sites.panels)
    ]
    runs = [ItemCount(len(panel.lengths)) for panel in sites.panels]
    return equations, build_fleet(equations, runs)


def _adapted(
    programs: Programs, manifest: SplitManifest, design: DesignMap, exact: FloatMatrix
) -> FloatMatrix:
    rules = study_config().matched
    rows = programs.rows_of(manifest.roles[SplitRole.ADAPT])
    panel = programs.panels_of(rows)
    cue = site_cue(programs, rows)
    targets = np.column_stack([cue_target(cue, rule) for rule in rules.adapted])
    equations = site_equations(design_matrix(design, panel.windows), panel.lengths, targets)
    fleet = build_fleet([equations], [ItemCount(len(rows))])
    columns = [rules.rules.index(rule) for rule in rules.adapted]
    reference = np.asarray(exact.take(columns, axis=1), dtype=np.float64)
    return np.asarray(personalized(fleet, reference).take(0, axis=0), dtype=np.float64)


@dataclass(frozen=True, slots=True)
class _Scoring:
    held: HeldOut
    rows: FloatMatrix


def _column(models: FloatMatrix, position: ItemCount) -> FloatMatrix:
    return np.asarray(models.take(position, axis=-1), dtype=np.float64)


def _measured(scoring: _Scoring, sites: FloatMatrix) -> tuple[FitMetrics, ...]:
    scores = np.asarray(scoring.rows @ sites.T, dtype=np.float64)
    return tuple(
        measure(scoring.held, np.asarray(scores.take(index, axis=1), dtype=np.float64))[0]
        for index in range(len(scores.T))
    )


def _fits(
    scoring: _Scoring, rules: tuple[TeachingRule, ...], learner: Learner, models: FloatMatrix
) -> list[FederatedFits]:
    return [
        FederatedFits(
            variant=FederatedVariant(learner=learner, rule=rule),
            fits=_measured(scoring, _column(models, ItemCount(position))),
        )
        for position, rule in enumerate(rules)
    ]


def _rotation_federated(programs: Programs, manifest: SplitManifest) -> RotationFederated:
    rules = study_config().matched
    sites, held = training_sites(programs, manifest), held_out(programs, manifest)
    design = fit_design(sites.panels)
    _, fleet = _site_equations(
        sites, design, DonorField(sites.views, frozenset(), manifest.rotation)
    )
    exact, averaged = shared_exact(fleet), federated_average(fleet)
    scoring = _Scoring(held, design_matrix(design, held.windows))
    stacks = {
        Learner.AVERAGED: averaged[np.newaxis],
        Learner.SHARED_EXACT: exact[np.newaxis],
        Learner.LOCAL_EXACT: local_exact(fleet),
        Learner.PRIVATE: personalized(fleet, exact),
        Learner.PRIVATE_AVERAGED: personalized(fleet, averaged),
    }
    results = [
        fits
        for learner, models in stacks.items()
        for fits in _fits(scoring, rules.rules, learner, models)
    ]
    adapted = _adapted(programs, manifest, design, exact)
    results += _fits(scoring, rules.adapted, Learner.ADAPTED, adapted[np.newaxis])
    return RotationFederated(
        rotation=manifest.rotation,
        supported=rotation_support(programs, manifest).supported,
        results=tuple(results),
    )


def _cached_rotation(programs: Programs, manifest: SplitManifest) -> RotationFederated:
    config = study_config()
    inputs = _FederatedInputs(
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
        forest=config.forest,
        compact=config.compact,
        matched=config.matched,
        support_minimum=ItemCount(config.evaluation.support_minimum),
        manifest=fingerprint(manifest),
    )
    compute = partial(_rotation_federated, programs, manifest)
    return reuse(CachedStage.FEDERATED, inputs, RotationFederated, compute)


@stage
def evaluate_federated(programs: Programs, splits: SplitReport) -> FederatedReport:
    results = in_parallel(
        partial(_cached_rotation, programs), splits.manifests, OperationName(CachedStage.FEDERATED)
    )
    report = summarize_federated(results)
    emit(
        LogLevel.INFO,
        LogEvent.FEDERATED_EVALUATED,
        {LogField.TOTAL: ItemCount(len(results)), LogField.SUPPORTED: report.supported_fits},
    )
    return report
