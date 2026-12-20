from collections.abc import Sequence
from dataclasses import dataclass
from functools import partial

import numpy as np

from fedcueguard.config import (
    CalibrationRules,
    CompactRules,
    CueRules,
    DataContract,
    DevelopmentTables,
    ForestRules,
    PermutationRules,
    PrivacyRules,
    TeacherRules,
    study_config,
)
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.evaluation.compact import (
    CompactReport,
    LayoutFit,
    RotationCompact,
    VariantFit,
    summarize_compact,
)
from fedcueguard.experiment.screen import SenderReport
from fedcueguard.experiment.support import (
    HeldOut,
    Sites,
    adaptation_panels,
    calibration_panels,
    held_out,
    measure,
    passed_senders,
    peer_proxy_maxima,
    rotation_support,
    site_upload,
    training_sites,
)
from fedcueguard.learning.calibration import pooled_calibration_thresholds, run_maxima
from fedcueguard.learning.ferns import (
    Coverage,
    active_columns,
    adapt_negative,
    cell_ids,
    cycles_layout,
    cyclic_layout,
    evidence_weights,
    histogram,
    project,
    quantize,
    run_cells,
    score_windows,
    window_histogram,
)
from fedcueguard.protocol.detector import (
    Detector,
    aggregate_uploads,
    aggregate_uploads_precision,
    decode_detector_cycles,
    detector_scores,
    encode_detector,
    encode_upload_precision,
)
from fedcueguard.protocol.donor import DonorField, Proxy, proxy_groups
from fedcueguard.runtime.logs import emit, stage, step
from fedcueguard.runtime.parallel import in_parallel
from fedcueguard.runtime.reuse import code_fingerprint, fingerprint, reuse
from fedcueguard.types import (
    Accounting,
    Architecture,
    ByteCount,
    CachedStage,
    CompactVariant,
    CycleCount,
    DataIntegrityError,
    FileDigest,
    FloatMatrix,
    FloatVector,
    FrozenRecord,
    GroupRule,
    IntMatrix,
    ItemCount,
    LogEvent,
    LogField,
    LogLevel,
    OperatingPoint,
    OperationName,
    Panels,
    Repetition,
    Rotation,
    RotationLab,
    SciencePackage,
    ScoreValue,
    Seed,
    Unit,
    UploadPrecision,
)


class _CompactInputs(FrozenRecord):
    code: FileDigest | None
    tables: DevelopmentTables
    contract: DataContract
    cue: CueRules
    sender: PermutationRules
    receiver: PermutationRules
    teacher: TeacherRules
    forest: ForestRules
    compact: CompactRules
    calibration: CalibrationRules
    privacy: PrivacyRules
    support_minimum: ItemCount
    manifest: FileDigest
    passed: tuple[Architecture, ...]


@dataclass(frozen=True, slots=True)
class CompactContext:
    rotation: Rotation
    sites: Sites
    held: HeldOut
    passed: frozenset[Architecture]


@dataclass(frozen=True, slots=True)
class TrainingLayout:
    layout: IntMatrix
    coverage: tuple[Coverage, ...]


@dataclass(frozen=True, slots=True)
class LayoutData(TrainingLayout):
    scored: IntMatrix
    adaptation: Coverage | None


@dataclass(frozen=True, slots=True)
class Fitted:
    fit: LayoutFit
    detector: Detector
    scores: FloatVector


def _proxies(context: CompactContext, variant: CompactVariant) -> tuple[Proxy, ...]:
    field = DonorField(context.sites.views, context.passed, context.rotation)
    return proxy_groups(field, variant, context.sites.panels)


def _adaptation(layout: IntMatrix, panel: Panels | None) -> Coverage | None:
    if panel is None or not panel.lengths.size:
        return None
    return run_cells(cell_ids(project(panel.windows, layout)), panel.lengths)


def training_layout(panels: Sequence[Panels], seed: Seed, repetition: Repetition) -> TrainingLayout:
    layout = cyclic_layout(active_columns([panel.windows for panel in panels]), seed, repetition)
    coverage = tuple(
        run_cells(cell_ids(project(panel.windows, layout)), panel.lengths) for panel in panels
    )
    return TrainingLayout(layout, coverage)


def panel_layout(
    panels: Sequence[Panels], held: HeldOut | Panels, seed: Seed, repetition: Repetition
) -> LayoutData:
    data = training_layout(panels, seed, repetition)
    layout = data.layout
    coverage = data.coverage
    scored = cell_ids(project(held.windows, layout))
    return LayoutData(
        layout,
        coverage,
        scored,
        _adaptation(layout, held.adaptation if isinstance(held, HeldOut) else None),
    )


def layout_data(context: CompactContext, repetition: Repetition) -> LayoutData:
    return panel_layout(context.sites.panels, context.held, context.rotation.seed, repetition)


def donor_variant() -> CompactVariant:
    rules = study_config().compact
    donor_rules = {GroupRule.DONOR, GroupRule.ADAPTIVE_DONOR}
    if rules.released.rule not in donor_rules or rules.released not in rules.variants:
        raise DataIntegrityError("The donor study must include the released donor variant")
    return rules.released


def _adapted(pooled: FloatMatrix, adaptation: Coverage | None) -> FloatMatrix:
    weight = study_config().compact.local_benign_weight
    if not weight or adaptation is None:
        return pooled
    return adapt_negative(pooled, adaptation, weight)


def _weights(pooled: FloatMatrix, adaptation: Coverage | None) -> FloatVector:
    return evidence_weights(_adapted(pooled, adaptation))


@dataclass(frozen=True, slots=True)
class _UploadSpec:
    rotation: Rotation
    sites: Sites
    accounting: Accounting


def _evidence(
    data: LayoutData, groups: Sequence[FloatVector], spec: _UploadSpec
) -> tuple[FloatVector, ByteCount]:
    providers = [
        RotationLab(rotation=spec.rotation, lab=spec.sites.views[index].lab)
        for index in range(len(data.coverage))
    ]
    uploads = [
        site_upload(coverage, found, spec.accounting, provider)
        for coverage, found, provider in zip(data.coverage, groups, providers, strict=True)
    ]
    cells = data.coverage[0].cells
    cost = ByteCount(sum(len(upload) for upload in uploads))
    if all(np.ptp(found) == 0 for found in groups):
        return np.zeros(cells), cost
    if spec.accounting is Accounting.VOTE:
        votes = [
            _weights(aggregate_uploads([upload], cells), data.adaptation) for upload in uploads
        ]
        return np.mean(votes, axis=0), cost
    return _weights(aggregate_uploads(uploads, cells), data.adaptation), cost


def _verified_cycles(
    detector: Detector, held: HeldOut | Panels, scores: FloatVector, cycles: CycleCount
) -> None:
    decoded = decode_detector_cycles(encode_detector(detector), cycles)
    replay = detector_scores(decoded, held.windows)
    if decoded.threshold != detector.threshold or not np.array_equal(replay, scores):
        raise DataIntegrityError("The serialized detector does not reproduce its scores")


def _verified(detector: Detector, held: HeldOut | Panels, scores: FloatVector) -> None:
    cycles = study_config().compact.cycles
    _verified_cycles(detector, held, scores, cycles)


def support_bytes(panels: Sequence[Panels]) -> ByteCount:
    width = len(panels[0].windows.T)
    packed = -(-width // Unit.BITS_PER_BYTE)
    uplink = len(panels) * 2 * packed
    downlink = len(panels) * packed
    return ByteCount(uplink + downlink)


def fit_proxies(
    context: CompactContext, data: LayoutData, proxies: tuple[Proxy, ...], accounting: Accounting
) -> Fitted:
    groups = [proxy.groups for proxy in proxies]
    weights, upload = _evidence(
        data, groups, _UploadSpec(context.rotation, context.sites, accounting)
    )
    levels = quantize(weights)
    scores = score_windows(data.scored, levels.values())
    peers = peer_proxy_maxima(context.sites.panels, groups, data.layout, levels)
    metrics, thresholds = measure(context.held, scores, peers)
    detector = Detector(data.layout, levels, thresholds[OperatingPoint.POPULATION_TAIL])
    fit = LayoutFit(
        metrics=metrics,
        detector_bytes=ByteCount(len(encode_detector(detector))),
        upload_bytes=upload,
        donor_bytes=ByteCount(sum(proxy.payload for proxy in proxies)),
        mask_bytes=support_bytes(context.sites.panels),
    )
    return Fitted(fit, detector, scores)


def _layout_fits(
    context: CompactContext, data: LayoutData, proxies: dict[CompactVariant, tuple[Proxy, ...]]
) -> tuple[LayoutFit, ...]:
    found = [
        fit_proxies(context, data, proxy, variant.accounting) for variant, proxy in proxies.items()
    ]
    released = found[list(proxies).index(donor_variant())]
    _verified(released.detector, context.held, released.scores)
    return tuple(item.fit for item in found)


def rotation_context(
    programs: Programs, manifest: SplitManifest, passed: frozenset[Architecture]
) -> CompactContext:
    return CompactContext(
        manifest.rotation,
        training_sites(programs, manifest),
        held_out(programs, manifest),
        passed,
    )


def _rotation_fit(
    programs: Programs, manifest: SplitManifest, passed: frozenset[Architecture]
) -> RotationCompact:
    config = study_config()
    context = rotation_context(programs, manifest, passed)
    proxies = {variant: _proxies(context, variant) for variant in config.compact.variants}
    first = config.compact.first_layout
    layouts = [
        _layout_fits(context, layout_data(context, Repetition(first + step)), proxies)
        for step in range(config.compact.layouts)
    ]
    fits = tuple(
        VariantFit(variant=variant, layouts=tuple(layout[index] for layout in layouts))
        for index, variant in enumerate(config.compact.variants)
    )
    donor = donor_variant()
    return RotationCompact(
        rotation=manifest.rotation,
        supported=rotation_support(programs, manifest).supported,
        donors_used=ItemCount(sum(proxy.accepted for proxy in proxies[donor])),
        fits=fits,
    )


def _cached_rotation(
    programs: Programs, screen: SenderReport, manifest: SplitManifest
) -> RotationCompact:
    config = study_config()
    passed = passed_senders(screen, manifest.rotation)
    inputs = _CompactInputs(
        code=code_fingerprint(
            (
                SciencePackage.DATASETS,
                SciencePackage.CORE,
                SciencePackage.LEARNING,
                SciencePackage.PROTOCOL,
                SciencePackage.EXPERIMENT,
            )
        ),
        tables=config.tables,
        contract=config.contract,
        cue=config.cue,
        sender=config.sender,
        receiver=config.receiver,
        teacher=config.teacher,
        forest=config.forest,
        compact=config.compact,
        calibration=config.calibration,
        privacy=config.privacy,
        support_minimum=ItemCount(config.evaluation.support_minimum),
        manifest=fingerprint(manifest),
        passed=passed,
    )
    compute = partial(_rotation_fit, programs, manifest, frozenset(passed))
    return reuse(CachedStage.COMPACT, inputs, RotationCompact, compute)


@dataclass(frozen=True, slots=True)
class Released:
    detector: Detector
    calibration_runs: ItemCount
    maxima: tuple[ScoreValue, ...]


@dataclass(frozen=True, slots=True)
class ReleaseSpec:
    layout: Repetition
    cycles: CycleCount


@step
def release_detector_cycles(
    programs: Programs, manifest: SplitManifest, screen: SenderReport, spec: ReleaseSpec
) -> Released:
    sites = training_sites(programs, manifest)
    passed = frozenset(passed_senders(screen, manifest.rotation))
    field = DonorField(sites.views, passed, manifest.rotation)
    variant = study_config().compact.released
    proxies = proxy_groups(field, variant, sites.panels)
    calibration = calibration_panels(programs, manifest)
    chosen = cycles_layout(
        active_columns([panel.windows for panel in sites.panels]),
        manifest.rotation.seed,
        spec.layout,
        spec.cycles,
    )
    coverage = tuple(
        run_cells(cell_ids(project(panel.windows, chosen)), panel.lengths) for panel in sites.panels
    )
    data = LayoutData(
        chosen,
        coverage,
        cell_ids(project(calibration.windows, chosen)),
        _adaptation(chosen, adaptation_panels(programs, manifest)),
    )
    groups = [proxy.groups for proxy in proxies]
    weights, _ = _evidence(data, groups, _UploadSpec(manifest.rotation, sites, variant.accounting))
    levels = quantize(weights)
    scores = score_windows(data.scored, levels.values())
    peers = peer_proxy_maxima(sites.panels, groups, chosen, levels)
    maxima = run_maxima(scores, calibration.lengths)
    thresholds = pooled_calibration_thresholds(maxima, peers)
    detector = Detector(chosen, levels, thresholds[OperatingPoint.POPULATION_TAIL])
    _verified_cycles(detector, calibration, scores, spec.cycles)
    return Released(
        detector,
        ItemCount(len(calibration.lengths)),
        tuple(ScoreValue(x.item()) for x in maxima.flat),
    )


@dataclass(frozen=True, slots=True)
class FittedDonorRotation:
    context: CompactContext
    data: LayoutData
    proxies: tuple[Proxy, ...]
    fitted: Fitted
    cut: ItemCount


@step
def fitted_donor_rotation(
    programs: Programs, manifest: SplitManifest, screen: SenderReport
) -> FittedDonorRotation:
    passed = frozenset(passed_senders(screen, manifest.rotation))
    context = rotation_context(programs, manifest, passed)
    variant = donor_variant()
    data = layout_data(context, Repetition(study_config().compact.first_layout))
    proxies = proxy_groups(
        DonorField(context.sites.views, passed, manifest.rotation), variant, context.sites.panels
    )
    fitted = fit_proxies(context, data, proxies, variant.accounting)
    cut = ItemCount(context.held.lengths.sum(dtype=np.int64).item())
    return FittedDonorRotation(context, data, proxies, fitted, cut)


@step
def release_detector(
    programs: Programs, manifest: SplitManifest, screen: SenderReport, layout: Repetition
) -> Released:
    spec = ReleaseSpec(layout, study_config().compact.cycles)
    return release_detector_cycles(programs, manifest, screen, spec)


@dataclass(frozen=True, slots=True)
class CrossSiteCompactSpec:
    seed: Seed
    cycles: CycleCount
    precision: UploadPrecision
    accounting: Accounting


@step
def cross_site_compact_scores(
    train_panels: Sequence[Panels],
    groups: Sequence[FloatVector],
    scored_windows: FloatMatrix,
    spec: CrossSiteCompactSpec,
) -> FloatVector:
    if not active_columns([panel.windows for panel in train_panels]).size:
        return np.zeros(len(scored_windows), dtype=np.float64)
    detector, _ = _cross_detector(
        train_panels, groups, spec, Repetition(study_config().compact.first_layout)
    )
    return detector_scores(detector, scored_windows)


def _cross_detector(
    train_panels: Sequence[Panels],
    groups: Sequence[FloatVector],
    spec: CrossSiteCompactSpec,
    repetition: Repetition,
) -> tuple[Detector, ByteCount]:
    active = active_columns([panel.windows for panel in train_panels])
    layout = cycles_layout(active, spec.seed, repetition, spec.cycles)
    coverage = tuple(
        run_cells(cell_ids(project(panel.windows, layout)), panel.lengths) for panel in train_panels
    )
    summarize = window_histogram if spec.accounting is Accounting.WINDOW else histogram
    uploads = [
        encode_upload_precision(summarize(cov, group), spec.precision)
        for cov, group in zip(coverage, groups, strict=True)
    ]
    pooled = aggregate_uploads_precision(uploads, coverage[0].cells, spec.precision)
    weights = (
        np.zeros(coverage[0].cells)
        if all(np.ptp(found) == 0 for found in groups)
        else evidence_weights(pooled)
    )
    encoded = encode_detector(Detector(layout, quantize(weights), None))
    width = ItemCount(len(train_panels[0].windows.T))
    return decode_detector_cycles(encoded, spec.cycles, width), ByteCount(
        sum(len(message) for message in uploads)
    )


def replicated_fit(
    context: CompactContext,
    proxies: tuple[Proxy, ...],
    spec: CrossSiteCompactSpec,
    repetition: Repetition,
) -> LayoutFit:
    groups = [p.groups for p in proxies]
    model, upload = _cross_detector(context.sites.panels, groups, spec, repetition)
    scores = detector_scores(model, context.held.windows)
    peers = peer_proxy_maxima(context.sites.panels, groups, model.layout, model.levels)
    metrics, thresholds = measure(context.held, scores, peers)
    detector = Detector(model.layout, model.levels, thresholds[OperatingPoint.POPULATION_TAIL])
    _verified_cycles(detector, context.held, scores, spec.cycles)
    return LayoutFit(
        metrics=metrics,
        detector_bytes=ByteCount(len(encode_detector(detector))),
        upload_bytes=upload,
        donor_bytes=ByteCount(sum(p.payload for p in proxies)),
        mask_bytes=support_bytes(context.sites.panels),
    )


@stage
def evaluate_compact(
    programs: Programs, splits: SplitReport, screen: SenderReport
) -> CompactReport:
    results = in_parallel(
        partial(_cached_rotation, programs, screen),
        splits.manifests,
        OperationName(CachedStage.COMPACT),
    )
    report = summarize_compact(results)
    emit(
        LogLevel.INFO,
        LogEvent.COMPACT_EVALUATED,
        {LogField.TOTAL: ItemCount(len(results)), LogField.SUPPORTED: report.supported_fits},
    )
    return report
