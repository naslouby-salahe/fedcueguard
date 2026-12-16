from collections.abc import Mapping
from dataclasses import dataclass
from functools import partial
from importlib.metadata import version

import numpy as np

from fedcueguard.config import (
    DataContract,
    DevelopmentTables,
    EvaluationRules,
    ForestRules,
    UncertaintyRules,
    study_config,
)
from fedcueguard.datasets.programs import Programs, source_order
from fedcueguard.datasets.splits import SplitManifest, SplitReport, build_components
from fedcueguard.evaluation.reweighting import reweighted_coverage
from fedcueguard.evaluation.studies.uncertainty import (
    FitDraws,
    UncertaintyReport,
    summarize_uncertainty,
)
from fedcueguard.experiment.evaluate import FitPlan, cached_scores, plan_fits
from fedcueguard.experiment.support import benign_test_runs, rotation_support
from fedcueguard.experiment.teach import TeachingReport
from fedcueguard.runtime.logs import emit, stage, step
from fedcueguard.runtime.parallel import in_parallel
from fedcueguard.runtime.reuse import code_fingerprint, fingerprint, reuse
from fedcueguard.types import (
    CachedStage,
    ComparisonRule,
    FileDigest,
    FloatMatrix,
    FloatVector,
    FrozenRecord,
    IntVector,
    ItemCount,
    Library,
    LibraryVersion,
    LogEvent,
    LogField,
    LogLevel,
    OperationName,
    Rotation,
    RotationLab,
    SciencePackage,
    Share,
    SplitRole,
)


class _UncertaintyInputs(FrozenRecord):
    code: FileDigest | None
    learner: LibraryVersion
    tables: DevelopmentTables
    contract: DataContract
    forest: ForestRules
    evaluation: EvaluationRules
    uncertainty: UncertaintyRules
    splits: FileDigest
    teaching: FileDigest


@dataclass(frozen=True, slots=True)
class _Context:
    programs: Programs
    manifests: Mapping[Rotation, SplitManifest]
    scores: Mapping[FileDigest, FloatMatrix]
    plan: FitPlan
    component_of: IntVector
    replicates: FloatMatrix


@step
def component_labels(programs: Programs) -> IntVector:
    components = build_components(programs)
    origin = source_order()
    firsts = np.array([origin[list(members)].min() for members in components])
    ranks = np.asarray(np.argsort(np.argsort(firsts)), dtype=np.int64)
    labels = np.zeros(len(programs.hashes), dtype=np.int64)
    for rank, members in zip(ranks.flat, components, strict=True):
        labels[list(members)] = rank
    return labels


def _provider_draws(context: _Context, provider: RotationLab) -> FitDraws:
    manifest = context.manifests[provider.rotation]
    rows = context.programs.rows_of(manifest.roles[SplitRole.TEST])
    lengths = context.programs.lengths[rows]
    windows = lengths.sum(dtype=np.int64).item()
    weights = np.vstack([np.ones(len(rows)), context.replicates[:, context.component_of[rows]]])
    benign = benign_test_runs(context.programs, manifest)
    draws: dict[ComparisonRule, FloatVector] = {}
    for rule in (ComparisonRule.FEDCUEGUARD, *study_config().uncertainty.comparators):
        matrix = context.scores[context.plan.fits[provider][rule]]
        scores = np.asarray(matrix.take(0, axis=0).take(range(windows)), dtype=np.float64)
        draws[rule] = reweighted_coverage(scores, lengths, benign, weights)
    split = {rule: list(values.flat) for rule, values in draws.items()}
    return FitDraws(
        provider=provider,
        supported=rotation_support(context.programs, manifest).supported,
        plain={rule: Share(values[0].item()) for rule, values in split.items()},
        draws={
            rule: tuple(Share(value.item()) for value in values[1:])
            for rule, values in split.items()
        },
    )


def _cached_report(
    programs: Programs, splits: SplitReport, teaching: TeachingReport
) -> UncertaintyReport:
    rules = study_config().uncertainty
    plan = plan_fits(programs, splits, teaching)
    matrices = in_parallel(
        partial(cached_scores, programs),
        list(plan.unique.values()),
        OperationName(CachedStage.FITS),
    )
    owner = component_labels(programs)
    context = _Context(
        programs=programs,
        manifests={manifest.rotation: manifest for manifest in splits.manifests},
        scores=dict(zip(plan.unique, matrices, strict=True)),
        plan=plan,
        component_of=owner,
        replicates=np.random.default_rng(rules.seed).exponential(
            size=(rules.draws, owner.max() + 1)
        ),
    )
    fits = in_parallel(
        partial(_provider_draws, context), list(plan.fits), OperationName(CachedStage.UNCERTAINTY)
    )
    return summarize_uncertainty(fits)


@stage
def evaluate_uncertainty(
    programs: Programs, splits: SplitReport, teaching: TeachingReport
) -> UncertaintyReport:
    config = study_config()
    inputs = _UncertaintyInputs(
        code=code_fingerprint(
            (
                SciencePackage.DATASETS,
                SciencePackage.CORE,
                SciencePackage.LEARNING,
                SciencePackage.EXPERIMENT,
            )
        ),
        learner=LibraryVersion(version(Library.SCIKIT_LEARN)),
        tables=config.tables,
        contract=config.contract,
        forest=config.forest,
        evaluation=config.evaluation,
        uncertainty=config.uncertainty,
        splits=fingerprint(splits),
        teaching=fingerprint(teaching),
    )
    compute = partial(_cached_report, programs, splits, teaching)
    report = reuse(CachedStage.UNCERTAINTY, inputs, UncertaintyReport, compute)
    emit(
        LogLevel.INFO,
        LogEvent.UNCERTAINTY_EVALUATED,
        {LogField.TOTAL: ItemCount(len(report.rows)), LogField.DRAWS: report.draws},
    )
    return report
