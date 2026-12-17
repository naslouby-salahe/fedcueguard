from functools import partial

from fedcueguard.config import (
    CompactRules,
    CueRules,
    DataContract,
    DevelopmentTables,
    EnrichmentRules,
    PermutationRules,
    TeacherRules,
    study_config,
)
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.evaluation.studies.sources.enrichment import (
    EnrichmentFits,
    EnrichmentReport,
    ProviderFits,
    RotationEnrichment,
    summarize_enrichment,
)
from fedcueguard.experiment.compact import (
    rotation_context,
)
from fedcueguard.experiment.screen import SenderReport
from fedcueguard.experiment.studies.sources.arms import arm_cell
from fedcueguard.experiment.studies.sources.mixes import Mix, Provider, Study, site_providers
from fedcueguard.experiment.support import passed_senders, rotation_support
from fedcueguard.runtime.logs import emit, stage
from fedcueguard.runtime.parallel import in_parallel
from fedcueguard.runtime.reuse import code_fingerprint, fingerprint, reuse
from fedcueguard.types import (
    Architecture,
    CachedStage,
    EnrichmentArm,
    EnrichmentSeries,
    EnrichmentVariant,
    FileDigest,
    FrozenRecord,
    ItemCount,
    LogEvent,
    LogField,
    LogLevel,
    OperationName,
    SciencePackage,
)


class _EnrichmentInputs(FrozenRecord):
    code: FileDigest | None
    tables: DevelopmentTables
    contract: DataContract
    cue: CueRules
    sender: PermutationRules
    receiver: PermutationRules
    teacher: TeacherRules
    compact: CompactRules
    enrichment: EnrichmentRules
    support_minimum: ItemCount
    manifest: FileDigest
    passed: tuple[Architecture, ...]


def _condition(
    study: Study, providers: list[Provider], series: EnrichmentSeries, positives: ItemCount
) -> list[EnrichmentFits]:
    rules = study_config().enrichment
    first = list(EnrichmentSeries).index(series) * rules.repetitions
    cells = [
        [
            arm_cell(study, provider, Mix(positives, ItemCount(first + repetition)))
            for repetition in range(rules.repetitions)
        ]
        for provider in providers
    ]
    return [
        EnrichmentFits(
            variant=EnrichmentVariant(series=series, positives=positives, arm=arm),
            providers=tuple(
                ProviderFits(
                    lab=provider.view.lab,
                    fits=tuple(cell[arm].metrics for cell in found),
                    errors=tuple(cell[arm].error for cell in found),
                )
                for provider, found in zip(providers, cells, strict=True)
            ),
        )
        for arm in EnrichmentArm
    ]


def _rotation_enrichment(
    programs: Programs, manifest: SplitManifest, passed: frozenset[Architecture]
) -> RotationEnrichment:
    supported = rotation_support(programs, manifest).supported
    if not supported:
        return RotationEnrichment(rotation=manifest.rotation, supported=supported, results=())
    context = rotation_context(programs, manifest, passed)
    study = Study(context, programs)
    providers = site_providers(programs, manifest, context)
    return RotationEnrichment(
        rotation=manifest.rotation,
        supported=supported,
        results=tuple(
            fits
            for series in EnrichmentSeries
            for positives in study_config().enrichment.positives
            for fits in _condition(study, providers, series, positives)
        ),
    )


def _cached_rotation(
    programs: Programs, screen: SenderReport, manifest: SplitManifest
) -> RotationEnrichment:
    config = study_config()
    passed = passed_senders(screen, manifest.rotation)
    inputs = _EnrichmentInputs(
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
        enrichment=config.enrichment,
        support_minimum=ItemCount(config.evaluation.support_minimum),
        manifest=fingerprint(manifest),
        passed=passed,
    )
    compute = partial(_rotation_enrichment, programs, manifest, frozenset(passed))
    return reuse(CachedStage.ENRICHMENT, inputs, RotationEnrichment, compute)


@stage
def evaluate_enrichment(
    programs: Programs, splits: SplitReport, screen: SenderReport
) -> EnrichmentReport:
    results = in_parallel(
        partial(_cached_rotation, programs, screen),
        splits.manifests,
        OperationName(CachedStage.ENRICHMENT),
    )
    report = summarize_enrichment(results)
    emit(
        LogLevel.INFO,
        LogEvent.ENRICHMENT_EVALUATED,
        {LogField.TOTAL: ItemCount(len(results)), LogField.SUPPORTED: report.supported_fits},
    )
    return report
