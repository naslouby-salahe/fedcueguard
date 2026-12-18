from collections.abc import Sequence
from dataclasses import dataclass, replace

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest
from fedcueguard.evaluation.compact import AdaptiveLayoutFit
from fedcueguard.experiment.compact import CompactContext, donor_variant, support_bytes
from fedcueguard.experiment.screen import SenderReport
from fedcueguard.experiment.support import (
    calibration_panels,
    measure,
    passed_senders,
    training_sites,
)
from fedcueguard.learning.adaptive_ferns import (
    AdaptiveTest,
    DiscoverySpec,
    EpisodeMasses,
    adaptive_evidence,
    boosted_episode_weights,
    discover_with_cost,
    disjoint_local_adapt,
    masses_from_groups,
    project_tests,
    weighted_histogram,
)
from fedcueguard.learning.calibration import pooled_calibration_thresholds, run_maxima
from fedcueguard.learning.ferns import (
    Coverage,
    cell_ids,
    cycles_layout,
    quantize,
    run_cells,
    score_windows,
)
from fedcueguard.protocol.detector import (
    AdaptiveDetector,
    adaptive_detector_scores,
    aggregate_invariant_uploads,
    decode_adaptive_detector,
    encode_adaptive_detector,
    encode_upload_precision,
)
from fedcueguard.protocol.donor import DonorField, Proxy, proxy_groups
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    ByteCount,
    CycleCount,
    DataIntegrityError,
    FloatMatrix,
    FloatVector,
    IntMatrix,
    ItemCount,
    OperatingPoint,
    Panels,
    ReleaseFormat,
    Repetition,
    ScoreValue,
    Seed,
    Share,
    Smoothing,
    Switch,
)


@dataclass(frozen=True, slots=True)
class AdaptiveFitSpec:
    seed: Seed
    repetition: Repetition
    smoothing: Smoothing
    worst_mix: Share
    boosted: Switch
    discovery: DiscoverySpec
    single_cut: Switch


@dataclass(frozen=True, slots=True)
class AdaptiveFit:
    detector: AdaptiveDetector
    upload_bytes: ByteCount
    discovery_up: ByteCount
    discovery_down: ByteCount
    boost_down: ByteCount
    calibration: Panels | None


@dataclass(frozen=True, slots=True)
class _AdaptiveStage:
    tests: tuple[AdaptiveTest, ...]
    layout: IntMatrix
    spec: AdaptiveFitSpec
    adaptation: Panels | None


@dataclass(frozen=True, slots=True)
class _StageFit:
    weights: FloatVector
    upload_bytes: ByteCount
    calibration: Panels | None


def dev_adaptive_spec(
    seed: Seed, repetition: Repetition, profile: ReleaseFormat
) -> AdaptiveFitSpec:
    rules = study_config().adaptive
    discovery = DiscoverySpec(
        max_tests=rules.max_tests,
        max_per_column=rules.max_per_column,
        stability_penalty=rules.dev_stability_penalty,
        keep_base=Switch(1),
    )
    return AdaptiveFitSpec(
        seed,
        repetition,
        study_config().compact.smoothing,
        rules.dev_worst_mix,
        Switch(profile is not ReleaseFormat.LEAN),
        discovery,
        Switch(profile is not ReleaseFormat.ADAPTIVE),
    )


def external_adaptive_spec(seed: Seed, boosted: Switch) -> AdaptiveFitSpec:
    rules = study_config().adaptive
    discovery = DiscoverySpec(
        max_tests=rules.external_max_tests,
        max_per_column=rules.max_per_column,
        stability_penalty=rules.stability_penalty,
        keep_base=Switch(0),
    )
    first = study_config().compact.first_layout
    return AdaptiveFitSpec(
        seed,
        Repetition(first),
        rules.external_smoothing,
        rules.external_worst_mix,
        boosted,
        discovery,
        Switch(0),
    )


def _stage_coverage(panels: Sequence[Panels], stage: _AdaptiveStage) -> tuple[Coverage, ...]:
    return tuple(
        run_cells(cell_ids(project_tests(panel.windows, stage.tests, stage.layout)), panel.lengths)
        for panel in panels
    )


def _fit_stage(
    panels: Sequence[Panels],
    masses: Sequence[EpisodeMasses],
    episode_weights: Sequence[FloatVector],
    stage: _AdaptiveStage,
) -> _StageFit:
    precision = study_config().adaptive.upload_precision
    coverage = _stage_coverage(panels, stage)
    summaries = [
        weighted_histogram(cov, mass, weight)
        for cov, mass, weight in zip(coverage, masses, episode_weights, strict=True)
    ]
    uploads = [encode_upload_precision(summary, precision) for summary in summaries]
    pooled = aggregate_invariant_uploads(
        uploads, coverage[0].cells, precision, stage.spec.worst_mix
    )
    remaining = stage.adaptation
    if stage.adaptation is not None:
        pooled, remaining = disjoint_local_adapt(
            pooled, stage.adaptation, stage.tests, stage.layout
        )
    return _StageFit(
        adaptive_evidence(pooled, stage.spec.smoothing),
        ByteCount(sum(len(upload) for upload in uploads)),
        remaining,
    )


def _boost_weights(
    panels: Sequence[Panels],
    masses: Sequence[EpisodeMasses],
    first: _AdaptiveStage,
    weights: FloatVector,
) -> list[FloatVector]:
    values = quantize(weights).values()
    return [
        boosted_episode_weights(
            panel,
            mass,
            score_windows(
                cell_ids(project_tests(panel.windows, first.tests, first.layout)), values
            ),
        )
        for panel, mass in zip(panels, masses, strict=True)
    ]


def fit_adaptive_model(
    panels: Sequence[Panels],
    masses: Sequence[EpisodeMasses],
    spec: AdaptiveFitSpec,
    adaptation: Panels | None,
) -> AdaptiveFit:
    rules = study_config().adaptive
    discovery = discover_with_cost(panels, masses, spec.discovery, spec.single_cut)
    tests = discovery.tests
    total = rules.base_cycles + spec.boosted * rules.boost_cycles
    layout = cycles_layout(
        np.arange(len(tests), dtype=np.int64), spec.seed, spec.repetition, CycleCount(total)
    )
    split = rules.base_cycles * len(tests)
    first = _AdaptiveStage(tests, layout[:, :split], spec, adaptation)
    uniform = [np.ones(len(mass.positive), dtype=np.float64) for mass in masses]
    base = _fit_stage(panels, masses, uniform, first)
    weights = base.weights
    upload = base.upload_bytes
    broadcast = ByteCount(0)
    if spec.boosted:
        intermediate = AdaptiveDetector(tests, first.layout, quantize(weights), None)
        broadcast = ByteCount(
            len(panels) * len(encode_adaptive_detector(intermediate, rules.base_cycles))
        )
        second = replace(first, layout=layout[:, split:])
        boost = _boost_weights(panels, masses, first, base.weights)
        extra = _fit_stage(panels, masses, boost, second)
        weights = np.concatenate([base.weights, extra.weights])
        upload = ByteCount(upload + extra.upload_bytes)
    detector = AdaptiveDetector(tests, layout, quantize(weights), None)
    return AdaptiveFit(
        detector, upload, discovery.uplink, discovery.downlink, broadcast, base.calibration
    )


def _adaptive_cycles(detector: AdaptiveDetector) -> CycleCount:
    return CycleCount(len(detector.layout.T) // len(detector.tests))


def _verified_adaptive(
    detector: AdaptiveDetector, windows: FloatMatrix, scores: FloatVector
) -> None:
    decoded = decode_adaptive_detector(
        encode_adaptive_detector(detector, _adaptive_cycles(detector))
    )
    replay = adaptive_detector_scores(decoded, windows)
    if decoded.threshold != detector.threshold or not np.array_equal(replay, scores):
        raise DataIntegrityError("The serialized adaptive detector does not reproduce its scores")


def replicated_adaptive_fit(
    context: CompactContext, proxies: tuple[Proxy, ...], spec: AdaptiveFitSpec
) -> AdaptiveLayoutFit:
    masses = [masses_from_groups(proxy.groups) for proxy in proxies]
    fit = fit_adaptive_model(context.sites.panels, masses, spec, None)
    scores = adaptive_detector_scores(fit.detector, context.held.windows)
    metrics, thresholds = measure(context.held, scores)
    detector = replace(fit.detector, threshold=thresholds[OperatingPoint.POPULATION_TAIL])
    _verified_adaptive(detector, context.held.windows, scores)
    cycles = _adaptive_cycles(detector)
    return AdaptiveLayoutFit(
        discovery_up=fit.discovery_up,
        discovery_down=fit.discovery_down,
        boost_down=fit.boost_down,
        metrics=metrics,
        detector_bytes=ByteCount(len(encode_adaptive_detector(detector, cycles))),
        upload_bytes=fit.upload_bytes,
        donor_bytes=ByteCount(sum(proxy.payload for proxy in proxies)),
        mask_bytes=support_bytes(context.sites.panels),
    )


@dataclass(frozen=True, slots=True)
class ReleasedAdaptive:
    detector: AdaptiveDetector
    calibration_runs: ItemCount
    maxima: tuple[ScoreValue, ...]


@step
def release_adaptive_detector(
    programs: Programs, manifest: SplitManifest, screen: SenderReport, spec: AdaptiveFitSpec
) -> ReleasedAdaptive:
    sites = training_sites(programs, manifest)
    passed = frozenset(passed_senders(screen, manifest.rotation))
    field = DonorField(sites.views, passed, manifest.rotation)
    proxies = proxy_groups(field, donor_variant(), sites.panels)
    calibration = calibration_panels(programs, manifest)
    masses = [masses_from_groups(proxy.groups) for proxy in proxies]
    fit = fit_adaptive_model(sites.panels, masses, spec, None)
    scores = adaptive_detector_scores(fit.detector, calibration.windows)
    maxima = run_maxima(scores, calibration.lengths)
    thresholds = pooled_calibration_thresholds(maxima, ())
    detector = replace(fit.detector, threshold=thresholds[OperatingPoint.POPULATION_TAIL])
    _verified_adaptive(detector, calibration.windows, scores)
    return ReleasedAdaptive(
        detector,
        ItemCount(len(calibration.lengths)),
        tuple(ScoreValue(x.item()) for x in maxima.flat),
    )
