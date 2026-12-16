from functools import partial
from importlib.metadata import version

from fedcueguard.config import (
    CompactRules,
    CueRules,
    DataContract,
    DevelopmentTables,
    ForestRules,
    ForestStudyRules,
    study_config,
)
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.evaluation.studies.forests import (
    ForestFits,
    ForestReport,
    RotationForests,
    summarize_forests,
)
from fedcueguard.experiment.studies.targets import site_target
from fedcueguard.experiment.support import (
    HeldOut,
    Sites,
    held_out,
    measure,
    rotation_support,
    training_sites,
)
from fedcueguard.learning.forest import pool_trees, tree_scores
from fedcueguard.protocol.donor import DonorField
from fedcueguard.runtime.logs import emit, stage
from fedcueguard.runtime.parallel import in_parallel
from fedcueguard.runtime.reuse import code_fingerprint, fingerprint, reuse
from fedcueguard.types import (
    CachedStage,
    FileDigest,
    FloatMatrix,
    ForestVariant,
    FrozenRecord,
    ItemCount,
    Library,
    LibraryVersion,
    LogEvent,
    LogField,
    LogLevel,
    OperationName,
    RotationLab,
    SciencePackage,
    SiteIndex,
    TeachingRule,
)


class _ForestInputs(FrozenRecord):
    code: FileDigest | None
    learner: LibraryVersion
    tables: DevelopmentTables
    contract: DataContract
    cue: CueRules
    forest: ForestRules
    study: ForestStudyRules
    compact: CompactRules
    manifest: FileDigest


def _site_trees(
    sites: Sites, held: HeldOut, field: DonorField, rule: TeachingRule
) -> list[FloatMatrix]:
    return [
        tree_scores(
            sites.panels[index],
            site_target(field, SiteIndex(index), rule),
            held.windows,
            RotationLab(rotation=field.rotation, lab=sites.views[index].lab),
        )
        for index in range(len(sites.views))
    ]


def _rotation_forests(programs: Programs, manifest: SplitManifest) -> RotationForests:
    study = study_config().forest_study
    sites, held = training_sites(programs, manifest), held_out(programs, manifest)
    field = DonorField(sites.views, frozenset(), manifest.rotation)
    results: list[ForestFits] = []
    for rule in study.rules:
        trees = _site_trees(sites, held, field, rule)
        results.extend(
            ForestFits(
                variant=ForestVariant(rule=rule, pooling=pooling),
                fits=tuple(measure(held, scores)[0] for scores in pool_trees(trees, pooling)),
            )
            for pooling in study.poolings
        )
    return RotationForests(
        rotation=manifest.rotation,
        supported=rotation_support(programs, manifest).supported,
        results=tuple(results),
    )


def _cached_rotation(programs: Programs, manifest: SplitManifest) -> RotationForests:
    config = study_config()
    inputs = _ForestInputs(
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
        study=config.forest_study,
        compact=config.compact,
        manifest=fingerprint(manifest),
    )
    compute = partial(_rotation_forests, programs, manifest)
    return reuse(CachedStage.FORESTS, inputs, RotationForests, compute)


@stage
def evaluate_forests(programs: Programs, splits: SplitReport) -> ForestReport:
    results = in_parallel(
        partial(_cached_rotation, programs),
        splits.manifests,
        OperationName(CachedStage.FORESTS),
    )
    report = summarize_forests(results)
    emit(
        LogLevel.INFO,
        LogEvent.FORESTS_EVALUATED,
        {LogField.TOTAL: ItemCount(len(results)), LogField.SUPPORTED: report.supported_fits},
    )
    return report
