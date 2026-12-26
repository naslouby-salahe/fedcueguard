from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.evaluation.metrics import available_mean, fit_metrics
from fedcueguard.evaluation.studies.extensions.calibration import (
    CalibrationCurveReport,
    CalibrationPointRow,
)
from fedcueguard.experiment.compact import fitted_donor_rotation
from fedcueguard.experiment.screen import SenderReport
from fedcueguard.experiment.support import rotation_support
from fedcueguard.learning.calibration import (
    calibration_rank,
    calibration_threshold,
    effective_alert_rate,
    run_maxima,
)
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    BoolVector,
    FloatVector,
    IntVector,
    ItemCount,
    Metric,
    OperatingPoint,
    Share,
)


@dataclass(frozen=True, slots=True)
class _CalibrationSource:
    cal_peaks: FloatVector
    test_scores: FloatVector
    test_lengths: IntVector
    test_benign: BoolVector


def _rotation_source(
    programs: Programs, manifest: SplitManifest, screen: SenderReport
) -> _CalibrationSource:
    donor = fitted_donor_rotation(programs, manifest, screen)
    return _CalibrationSource(
        run_maxima(donor.fitted.scores[donor.cut :], donor.context.held.calibration),
        donor.fitted.scores[: donor.cut],
        donor.context.held.lengths,
        donor.context.held.benign,
    )


def _evaluate_sample_size(
    sample_count: ItemCount, sources: list[_CalibrationSource]
) -> CalibrationPointRow:
    rules = study_config().calibration_curve
    rng = np.random.default_rng(rules.seed + sample_count)
    rank = calibration_rank(sample_count, OperatingPoint.POPULATION_TAIL)
    eff = effective_alert_rate(sample_count, rank)
    marg_fpr: list[Share | None] = []
    tail_fpr: list[Share | None] = []
    marg_cov: list[Share | None] = []
    tail_cov: list[Share | None] = []
    eligible = [s for s in sources if sample_count <= s.cal_peaks.size]
    for src in eligible:
        for _ in range(rules.draws):
            subset = rng.choice(src.cal_peaks, size=sample_count, replace=False)
            thresholds = {
                OperatingPoint.MARGINAL: calibration_threshold(subset, OperatingPoint.MARGINAL),
                OperatingPoint.POPULATION_TAIL: calibration_threshold(
                    subset, OperatingPoint.POPULATION_TAIL
                ),
            }
            metrics = fit_metrics(src.test_scores, src.test_lengths, src.test_benign, thresholds)
            marg_fpr.append(metrics[OperatingPoint.MARGINAL][Metric.FALSE_ALERTS])
            tail_fpr.append(metrics[OperatingPoint.POPULATION_TAIL][Metric.FALSE_ALERTS])
            marg_cov.append(metrics[OperatingPoint.MARGINAL][Metric.COVERAGE])
            tail_cov.append(metrics[OperatingPoint.POPULATION_TAIL][Metric.COVERAGE])
    return CalibrationPointRow(
        eligible_rotations=ItemCount(len(eligible)),
        sample_count=sample_count,
        effective_rate=Share(1.0) if eff is None else eff,
        marginal_false_alerts=available_mean(marg_fpr),
        tail_false_alerts=available_mean(tail_fpr),
        marginal_coverage=available_mean(marg_cov),
        tail_coverage=available_mean(tail_cov),
    )


@step
def evaluate_calibration_curve(
    programs: Programs, splits: SplitReport, screen: SenderReport
) -> CalibrationCurveReport:
    supported = [m for m in splits.manifests if rotation_support(programs, m).supported]
    sources = [_rotation_source(programs, manifest, screen) for manifest in supported]
    rules = study_config().calibration_curve
    rows = tuple(_evaluate_sample_size(count, sources) for count in rules.sample_counts)
    return CalibrationCurveReport(
        draws=ItemCount(rules.draws),
        alert_rate=study_config().calibration.alert_rate,
        rows=rows,
    )
