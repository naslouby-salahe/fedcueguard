import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.evaluation.compact import LayoutFit
from fedcueguard.experiment.adaptive.prefix_training import prefix_variant, train_prefix
from fedcueguard.experiment.compact import (
    Released,
    release_detector,
    support_bytes,
)
from fedcueguard.experiment.screen import SenderReport, screen_senders
from fedcueguard.experiment.support import (
    HeldOut,
    Sites,
    calibration_panels,
    held_out,
    measure,
    rotation_support,
    training_sites,
)
from fedcueguard.learning.calibration import calibration_threshold, run_maxima
from fedcueguard.learning.residual import (
    prefix_running_mean,
)
from fedcueguard.learning.stream_calibration import (
    ScoredRuns,
    default_accumulator_spec,
    resettable_stream_scores,
    restart_aware_threshold,
)
from fedcueguard.protocol.detector import (
    Detector,
    decode_detector,
    detector_scores,
    encode_detector,
)
from fedcueguard.runtime.logs import stage, step
from fedcueguard.types import (
    ByteCount,
    CompactVariant,
    DataIntegrityError,
    FitMetrics,
    FrozenRecord,
    ItemCount,
    OperatingPoint,
    PrefixPlan,
    ReleaseFormat,
    Repetition,
    Rotation,
    ScoreValue,
)


class PrefixFit(FrozenRecord):
    rotation: Rotation
    profile: ReleaseFormat
    layout: Repetition
    fit: LayoutFit
    teacher_delivery_bytes: ByteCount
    threshold: ScoreValue | None
    resettable_metrics: FitMetrics
    restart_aware_threshold: ScoreValue | None
    window_metrics: FitMetrics
    window_threshold: ScoreValue | None


class PrefixReport(FrozenRecord):
    folds: ItemCount
    fits: tuple[PrefixFit, ...]


def release_variant(profile: ReleaseFormat) -> CompactVariant:
    if profile in (
        ReleaseFormat.RESIDUAL,
        ReleaseFormat.GUARDED_RESIDUAL,
        ReleaseFormat.TRAFFIC_SOFT,
        ReleaseFormat.RESIDUAL_WINDOW,
        ReleaseFormat.GUARDED_RESIDUAL_WINDOW,
        ReleaseFormat.TRAFFIC_SOFT_WINDOW,
    ):
        return prefix_variant(profile)
    return study_config().compact.released


@step
def release_compact_profile(
    programs: Programs, manifest: SplitManifest, screen: SenderReport, plan: PrefixPlan
) -> Released:
    if manifest.rotation != plan.rotation:
        raise DataIntegrityError("Prefix rotation mismatch")
    if plan.profile is ReleaseFormat.CYCLIC:
        return release_detector(programs, manifest, screen, plan.layout)
    model = train_prefix(training_sites(programs, manifest), plan, screen)
    cal = calibration_panels(programs, manifest)
    raw = detector_scores(model.detector, cal.windows)
    scores = (
        raw
        if plan.profile
        in (
            ReleaseFormat.RESIDUAL_WINDOW,
            ReleaseFormat.GUARDED_RESIDUAL_WINDOW,
            ReleaseFormat.TRAFFIC_SOFT_WINDOW,
        )
        else prefix_running_mean(raw, cal.lengths, ItemCount(0))
    )
    maxima = run_maxima(scores, cal.lengths)
    threshold = calibration_threshold(maxima, OperatingPoint.POPULATION_TAIL)
    detector = Detector(model.detector.layout, model.detector.levels, threshold)
    return Released(
        detector, ItemCount(len(maxima)), tuple(ScoreValue(x.item()) for x in maxima.flat)
    )


def _evaluate(sites: Sites, held: HeldOut, screen: SenderReport, plan: PrefixPlan) -> PrefixFit:
    model = train_prefix(sites, plan, screen)
    raw = detector_scores(model.detector, held.windows)
    lengths = np.concatenate((held.lengths, held.calibration))
    scores = prefix_running_mean(raw, lengths, ItemCount(0))
    metrics, cuts = measure(held, scores)
    window_metrics, window_cuts = measure(held, raw)
    reset_metrics, _ = measure(
        held, resettable_stream_scores(raw, default_accumulator_spec(), lengths)
    )
    threshold = cuts[OperatingPoint.POPULATION_TAIL]
    detector = Detector(model.detector.layout, model.detector.levels, threshold)
    payload = encode_detector(detector)
    restored = decode_detector(payload)
    replay = prefix_running_mean(detector_scores(restored, held.windows), lengths, ItemCount(0))
    if restored.threshold != threshold or not np.array_equal(replay, scores):
        raise DataIntegrityError("Prefix replay mismatch")
    fit = LayoutFit(
        metrics=metrics,
        detector_bytes=ByteCount(len(payload)),
        upload_bytes=model.upload,
        donor_bytes=model.donor,
        mask_bytes=support_bytes(sites.panels),
    )
    return PrefixFit(
        rotation=plan.rotation,
        profile=plan.profile,
        layout=plan.layout,
        fit=fit,
        teacher_delivery_bytes=model.delivery,
        threshold=threshold,
        resettable_metrics=reset_metrics,
        restart_aware_threshold=restart_aware_threshold(
            ScoredRuns(raw[held.lengths.sum() :], held.calibration), default_accumulator_spec()
        ),
        window_metrics=window_metrics,
        window_threshold=window_cuts[OperatingPoint.POPULATION_TAIL],
    )


@stage
def evaluate_residual(programs: Programs, splits: SplitReport) -> PrefixReport:
    rules = study_config().compact
    screen = screen_senders(programs, splits)
    fits: list[PrefixFit] = []
    for manifest in splits.manifests:
        if not rotation_support(programs, manifest).supported:
            continue
        sites = training_sites(programs, manifest)
        held = held_out(programs, manifest)
        for profile in (
            ReleaseFormat.RESIDUAL,
            ReleaseFormat.GUARDED_RESIDUAL,
            ReleaseFormat.TRAFFIC_SOFT,
        ):
            plan = PrefixPlan(manifest.rotation, rules.first_layout, profile)
            fits.append(_evaluate(sites, held, screen, plan))
    return PrefixReport(folds=ItemCount(rules.teacher_folds), fits=tuple(fits))
