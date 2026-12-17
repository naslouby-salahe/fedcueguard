from dataclasses import dataclass
from statistics import fmean

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport, deduplicate_runs
from fedcueguard.evaluation.metrics import fit_metrics
from fedcueguard.evaluation.studies.extensions.drift import (
    DedupRow,
    DriftPolicyRow,
    DriftReport,
)
from fedcueguard.experiment.compact import fitted_donor_rotation
from fedcueguard.experiment.screen import SenderReport
from fedcueguard.experiment.support import peer_proxy_maxima, rotation_support
from fedcueguard.learning.calibration import pooled_calibration_thresholds, run_maxima
from fedcueguard.learning.stream_calibration import (
    StreamOutcome,
    StreamPolicySpec,
    evaluate_stream_policy,
)
from fedcueguard.protocol.detector import detector_scores
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    BoolVector,
    CalibrationPolicy,
    DedupMode,
    FloatVector,
    ItemCount,
    Measurement,
    Metric,
    OperatingPoint,
    Percent,
    Share,
    SplitRole,
)


@dataclass(frozen=True, slots=True)
class _PolicyCase:
    spec: StreamPolicySpec
    parameter: Measurement


@dataclass(frozen=True, slots=True)
class _RotationStream:
    calibration: FloatVector
    test_peaks: FloatVector
    test_benign: BoolVector


@dataclass(frozen=True, slots=True)
class _DedupObs:
    calibration_runs: ItemCount
    tail_false_alerts: Share
    marginal_false_alerts: Share
    tail_coverage: Share


def _or_zero(value: Share | None) -> Share:
    return Share(0.0) if value is None else value


def _rotation_stream(
    programs: Programs, manifest: SplitManifest, screen: SenderReport
) -> _RotationStream:
    donor = fitted_donor_rotation(programs, manifest, screen)
    cal_peaks = run_maxima(donor.fitted.scores[donor.cut :], donor.context.held.calibration)
    test_peaks = run_maxima(donor.fitted.scores[: donor.cut], donor.context.held.lengths)
    return _RotationStream(cal_peaks, test_peaks, donor.context.held.benign)


def _policy_cases() -> tuple[_PolicyCase, ...]:
    rules = study_config().drift
    default_window = rules.sliding_windows[0]
    default_decay = rules.decay_factors[0]
    default_step = study_config().calibration.aci_step
    cases: list[_PolicyCase] = [
        _PolicyCase(
            StreamPolicySpec(CalibrationPolicy.STATIC, default_window, default_decay, default_step),
            Measurement(0.0),
        )
    ]
    cases.extend(
        _PolicyCase(
            StreamPolicySpec(CalibrationPolicy.SLIDING_WINDOW, win, default_decay, default_step),
            Measurement(win),
        )
        for win in rules.sliding_windows
    )
    cases.extend(
        _PolicyCase(
            StreamPolicySpec(
                CalibrationPolicy.EXPONENTIAL_DECAY, default_window, decay, default_step
            ),
            Measurement(decay),
        )
        for decay in rules.decay_factors
    )
    cases.extend(
        _PolicyCase(
            StreamPolicySpec(
                CalibrationPolicy.ADAPTIVE_CONFORMAL, default_window, default_decay, step_val
            ),
            Measurement(step_val),
        )
        for step_val in rules.aci_steps
    )
    return tuple(cases)


def _dedup_rotation(
    programs: Programs, manifest: SplitManifest, screen: SenderReport, mode: DedupMode
) -> _DedupObs:
    donor = fitted_donor_rotation(programs, manifest, screen)
    cal_names = manifest.roles[SplitRole.CALIBRATION]
    kept = deduplicate_runs(programs, cal_names) if mode is DedupMode.DEDUPLICATED else cal_names
    cal_panel = programs.panels_of(programs.rows_of(kept))
    test_panel = programs.panels_of(programs.rows_of(manifest.roles[SplitRole.TEST]))
    cal_scores = (
        donor.fitted.scores[donor.cut :]
        if mode is DedupMode.DEDUPLICATED
        else detector_scores(donor.fitted.detector, cal_panel.windows)
    )
    peers = peer_proxy_maxima(
        donor.context.sites.panels,
        [item.groups for item in donor.proxies],
        donor.data.layout,
        donor.fitted.detector.levels,
    )
    metrics = (
        donor.fitted.fit.metrics
        if mode is DedupMode.DEDUPLICATED
        else fit_metrics(
            donor.fitted.scores[: donor.cut],
            test_panel.lengths,
            donor.context.held.benign,
            pooled_calibration_thresholds(run_maxima(cal_scores, cal_panel.lengths), peers),
        )
    )
    return _DedupObs(
        calibration_runs=ItemCount(len(kept)),
        tail_false_alerts=_or_zero(metrics[OperatingPoint.POPULATION_TAIL][Metric.FALSE_ALERTS]),
        marginal_false_alerts=_or_zero(metrics[OperatingPoint.MARGINAL][Metric.FALSE_ALERTS]),
        tail_coverage=_or_zero(metrics[OperatingPoint.POPULATION_TAIL][Metric.COVERAGE]),
    )


def _mean_dedup_row(mode: DedupMode, per_rot: list[_DedupObs]) -> DedupRow:
    if not per_rot:
        zero = Share(0.0)
        return DedupRow(
            mode=mode,
            calibration_runs=ItemCount(0),
            tail_false_alerts=zero,
            marginal_false_alerts=zero,
            tail_coverage=zero,
        )
    return DedupRow(
        mode=mode,
        calibration_runs=ItemCount(round(fmean(item.calibration_runs for item in per_rot))),
        tail_false_alerts=Share(fmean(item.tail_false_alerts for item in per_rot)),
        marginal_false_alerts=Share(fmean(item.marginal_false_alerts for item in per_rot)),
        tail_coverage=Share(fmean(item.tail_coverage for item in per_rot)),
    )


def _dedup_rows(
    programs: Programs, splits: SplitReport, screen: SenderReport
) -> tuple[DedupRow, ...]:
    supported = [m for m in splits.manifests if rotation_support(programs, m).supported]
    return tuple(
        _mean_dedup_row(
            mode, [_dedup_rotation(programs, manifest, screen, mode) for manifest in supported]
        )
        for mode in DedupMode
    )


def _evaluate_policy_row(case: _PolicyCase, streams: list[_RotationStream]) -> DriftPolicyRow:
    outcomes: list[StreamOutcome] = [
        evaluate_stream_policy(case.spec, st.calibration, st.test_peaks, st.test_benign)
        for st in streams
    ]
    return DriftPolicyRow(
        policy=case.spec.policy,
        parameter=case.parameter,
        false_alerts=Percent(fmean(out.false_alerts for out in outcomes))
        if outcomes
        else Percent(0.0),
        coverage=Percent(fmean(out.coverage for out in outcomes)) if outcomes else Percent(0.0),
        any_hit=Percent(fmean(out.any_hit for out in outcomes)) if outcomes else Percent(0.0),
    )


@step
def evaluate_drift(programs: Programs, splits: SplitReport, screen: SenderReport) -> DriftReport:
    supported = [m for m in splits.manifests if rotation_support(programs, m).supported]
    streams = [_rotation_stream(programs, manifest, screen) for manifest in supported]
    policy_rows = tuple(_evaluate_policy_row(case, streams) for case in _policy_cases())
    dedup = _dedup_rows(programs, splits, screen)
    return DriftReport(
        rotations=ItemCount(len(supported)), dedup_rows=dedup, policy_rows=policy_rows
    )
