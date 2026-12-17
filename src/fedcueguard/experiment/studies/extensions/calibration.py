from dataclasses import dataclass
from statistics import fmean

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.evaluation.metrics import fit_metrics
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


def _or_zero(value: Share | None) -> Share:
    return Share(0.0) if value is None else value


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
    marg_fpr: list[Share] = []
    tail_fpr: list[Share] = []
    marg_cov: list[Share] = []
    tail_cov: list[Share] = []
    for src in sources:
        replace = sample_count > src.cal_peaks.size
        for _ in range(rules.draws):
            subset = rng.choice(src.cal_peaks, size=sample_count, replace=replace)
            thresholds = {
                OperatingPoint.MARGINAL: calibration_threshold(subset, OperatingPoint.MARGINAL),
                OperatingPoint.POPULATION_TAIL: calibration_threshold(
                    subset, OperatingPoint.POPULATION_TAIL
                ),
            }
            metrics = fit_metrics(src.test_scores, src.test_lengths, src.test_benign, thresholds)
            marg_fpr.append(_or_zero(metrics[OperatingPoint.MARGINAL][Metric.FALSE_ALERTS]))
            tail_fpr.append(_or_zero(metrics[OperatingPoint.POPULATION_TAIL][Metric.FALSE_ALERTS]))
            marg_cov.append(_or_zero(metrics[OperatingPoint.MARGINAL][Metric.COVERAGE]))
            tail_cov.append(_or_zero(metrics[OperatingPoint.POPULATION_TAIL][Metric.COVERAGE]))
    return CalibrationPointRow(
        sample_count=sample_count,
        effective_rate=Share(1.0) if eff is None else eff,
        marginal_false_alerts=Share(fmean(marg_fpr)) if marg_fpr else Share(0.0),
        tail_false_alerts=Share(fmean(tail_fpr)) if tail_fpr else Share(0.0),
        marginal_coverage=Share(fmean(marg_cov)) if marg_cov else Share(0.0),
        tail_coverage=Share(fmean(tail_cov)) if tail_cov else Share(0.0),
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
