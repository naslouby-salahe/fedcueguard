from functools import partial

from fedcueguard.config import (
    CompactRules,
    CueRules,
    DataContract,
    DevelopmentTables,
    PermutationRules,
    study_config,
)
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.evaluation.studies.sources.subsets import (
    RotationSubsets,
    SubsetFits,
    SubsetReport,
    summarize_subsets,
)
from fedcueguard.experiment.compact import (
    CompactContext,
    fit_proxies,
    panel_layout,
    rotation_context,
)
from fedcueguard.experiment.screen import SenderReport
from fedcueguard.experiment.support import Sites, passed_senders, rotation_support
from fedcueguard.protocol.donor import DonorField, Proxy, proxy_groups
from fedcueguard.runtime.logs import emit, stage
from fedcueguard.runtime.parallel import in_parallel
from fedcueguard.runtime.reuse import code_fingerprint, fingerprint, reuse
from fedcueguard.types import (
    Accounting,
    Architecture,
    CachedStage,
    CompactVariant,
    FileDigest,
    FitMetrics,
    FrozenRecord,
    GroupRule,
    ItemCount,
    LogEvent,
    LogField,
    LogLevel,
    OperationName,
    Repetition,
    SciencePackage,
    SubsetRule,
    SubsetVariant,
)


class _SubsetInputs(FrozenRecord):
    code: FileDigest | None
    tables: DevelopmentTables
    contract: DataContract
    cue: CueRules
    sender: PermutationRules
    receiver: PermutationRules
    compact: CompactRules
    subsets: tuple[SubsetVariant, ...]
    support_minimum: ItemCount
    manifest: FileDigest
    passed: tuple[Architecture, ...]


def _compact_variant(rule: SubsetRule) -> CompactVariant:
    match rule:
        case SubsetRule.LOCAL:
            return CompactVariant(
                rule=GroupRule.LOCAL_HOST, accounting=Accounting.EXPOSURE, donors=ItemCount(0)
            )
        case SubsetRule.TRAFFIC:
            return CompactVariant(
                rule=GroupRule.TWO_MEANS, accounting=Accounting.EXPOSURE, donors=ItemCount(0)
            )
        case SubsetRule.ABOVE_MEAN:
            return CompactVariant(
                rule=GroupRule.ABOVE_MEAN, accounting=Accounting.EXPOSURE, donors=ItemCount(0)
            )
        case SubsetRule.DONOR | SubsetRule.EXCHANGE:
            return CompactVariant(
                rule=GroupRule.DONOR, accounting=Accounting.EXPOSURE, donors=ItemCount(1)
            )


def _proxies(
    context: CompactContext, variant: SubsetVariant, everyone: dict[SubsetRule, tuple[Proxy, ...]]
) -> tuple[Proxy, ...]:
    if variant.rule is SubsetRule.EXCHANGE:
        views = [context.sites.views[site] for site in variant.sites]
        panels = [context.sites.panels[site] for site in variant.sites]
        field = DonorField(
            views, context.passed.intersection(view.lab for view in views), context.rotation
        )
        return proxy_groups(field, _compact_variant(variant.rule), panels)
    return tuple(everyone[variant.rule][site] for site in variant.sites)


def _variant_fits(
    context: CompactContext, variant: SubsetVariant, proxies: tuple[Proxy, ...]
) -> tuple[FitMetrics, ...]:
    config = study_config().compact
    panels = [context.sites.panels[site] for site in variant.sites]
    sites = Sites(tuple(context.sites.views[site] for site in variant.sites), tuple(panels))
    return tuple(
        fit_proxies(
            CompactContext(context.rotation, sites, context.held, context.passed),
            panel_layout(
                panels, context.held, context.rotation.seed, Repetition(config.first_layout + step)
            ),
            proxies,
            _compact_variant(variant.rule).accounting,
        ).fit.metrics
        for step in range(config.layouts)
    )


def _rotation_subsets(
    programs: Programs, manifest: SplitManifest, passed: frozenset[Architecture]
) -> RotationSubsets:
    context = rotation_context(programs, manifest, passed)
    field = DonorField(context.sites.views, passed, manifest.rotation)
    everyone = {
        rule: proxy_groups(field, _compact_variant(rule), context.sites.panels)
        for rule in SubsetRule
    }
    return RotationSubsets(
        rotation=manifest.rotation,
        supported=rotation_support(programs, manifest).supported,
        results=tuple(
            SubsetFits(
                variant=variant,
                fits=_variant_fits(context, variant, _proxies(context, variant, everyone)),
            )
            for variant in study_config().subsets
        ),
    )


def _cached_rotation(
    programs: Programs, screen: SenderReport, manifest: SplitManifest
) -> RotationSubsets:
    config = study_config()
    passed = passed_senders(screen, manifest.rotation)
    inputs = _SubsetInputs(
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
        compact=config.compact,
        subsets=config.subsets,
        support_minimum=ItemCount(config.evaluation.support_minimum),
        manifest=fingerprint(manifest),
        passed=passed,
    )
    compute = partial(_rotation_subsets, programs, manifest, frozenset(passed))
    return reuse(CachedStage.SUBSETS, inputs, RotationSubsets, compute)


@stage
def evaluate_subsets(programs: Programs, splits: SplitReport, screen: SenderReport) -> SubsetReport:
    results = in_parallel(
        partial(_cached_rotation, programs, screen),
        splits.manifests,
        OperationName(CachedStage.SUBSETS),
    )
    report = summarize_subsets(results)
    emit(
        LogLevel.INFO,
        LogEvent.SUBSETS_EVALUATED,
        {LogField.TOTAL: ItemCount(len(results)), LogField.SUPPORTED: report.supported_fits},
    )
    return report
