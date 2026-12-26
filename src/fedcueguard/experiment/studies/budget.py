from functools import partial
from importlib.metadata import version

import numpy as np

from fedcueguard.config import (
    BudgetRules,
    CompactRules,
    CueRules,
    DataContract,
    DevelopmentTables,
    ForestRules,
    PermutationRules,
    TeacherRules,
    study_config,
)
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.evaluation.studies.budget import (
    BudgetFit,
    BudgetReport,
    RotationBudget,
    summarize_budget,
)
from fedcueguard.experiment.screen import SenderReport
from fedcueguard.experiment.studies.targets import site_target
from fedcueguard.experiment.support import (
    HeldOut,
    Sites,
    held_out,
    measure,
    passed_senders,
    rotation_support,
    training_sites,
)
from fedcueguard.learning.forest import deployed_forest
from fedcueguard.protocol.donor import DonorField
from fedcueguard.runtime.logs import emit, stage
from fedcueguard.runtime.parallel import in_parallel
from fedcueguard.runtime.reuse import code_fingerprint, fingerprint, reuse
from fedcueguard.types import (
    Architecture,
    BudgetVariant,
    ByteCount,
    CachedStage,
    FileDigest,
    FrozenRecord,
    ItemCount,
    Lesson,
    Library,
    LibraryVersion,
    LogEvent,
    LogField,
    LogLevel,
    OperationName,
    RotationLab,
    SciencePackage,
    SiteIndex,
)


class _BudgetInputs(FrozenRecord):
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
    budget: BudgetRules
    support_minimum: ItemCount
    manifest: FileDigest
    passed: tuple[Architecture, ...]


def _variants() -> list[BudgetVariant]:
    rules = study_config().budget
    return [BudgetVariant(rule=rule, leaves=rules.leaves) for rule in rules.capped] + [
        BudgetVariant(rule=rule, leaves=None) for rule in rules.uncapped
    ]


def _fit(sites: Sites, held: HeldOut, field: DonorField, variant: BudgetVariant) -> BudgetFit:
    forests = [
        deployed_forest(
            Lesson(sites.panels[index], site_target(field, SiteIndex(index), variant.rule)),
            held.windows,
            RotationLab(rotation=field.rotation, lab=sites.views[index].lab),
            variant.leaves,
        )
        for index in range(len(sites.views))
    ]
    scores = np.mean(np.concatenate([forest.scores for forest in forests]), axis=0)
    return BudgetFit(
        variant=variant,
        metrics=measure(held, np.asarray(scores, dtype=np.float64))[0],
        size=ByteCount(sum(forest.size for forest in forests) + study_config().budget.header),
    )


def _rotation_budget(
    programs: Programs, manifest: SplitManifest, passed: frozenset[Architecture]
) -> RotationBudget:
    sites, held = training_sites(programs, manifest), held_out(programs, manifest)
    field = DonorField(sites.views, passed, manifest.rotation)
    return RotationBudget(
        rotation=manifest.rotation,
        supported=rotation_support(programs, manifest).supported,
        fits=tuple(_fit(sites, held, field, variant) for variant in _variants()),
    )


def _cached_rotation(
    programs: Programs, screen: SenderReport, manifest: SplitManifest
) -> RotationBudget:
    config = study_config()
    passed = passed_senders(screen, manifest.rotation)
    inputs = _BudgetInputs(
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
        budget=config.budget,
        support_minimum=ItemCount(config.evaluation.support_minimum),
        manifest=fingerprint(manifest),
        passed=passed,
    )
    compute = partial(_rotation_budget, programs, manifest, frozenset(passed))
    return reuse(CachedStage.BUDGET, inputs, RotationBudget, compute)


@stage
def evaluate_budget(programs: Programs, splits: SplitReport, screen: SenderReport) -> BudgetReport:
    results = in_parallel(
        partial(_cached_rotation, programs, screen),
        splits.manifests,
        OperationName(CachedStage.BUDGET),
    )
    report = summarize_budget(results)
    emit(
        LogLevel.INFO,
        LogEvent.BUDGET_EVALUATED,
        {LogField.TOTAL: ItemCount(len(results)), LogField.SUPPORTED: report.supported_fits},
    )
    return report
