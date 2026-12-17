from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from statistics import fmean

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    BoolVector,
    FitMetrics,
    FloatVector,
    IntVector,
    Metric,
    OperatingPoint,
    ScoreValue,
    Share,
    Thresholds,
)


@dataclass(frozen=True, slots=True)
class _Side:
    values: FloatVector
    weights: FloatVector


@dataclass(frozen=True, slots=True)
class _Curve:
    false_alerts: FloatVector
    reached: FloatVector


@dataclass(frozen=True, slots=True)
class _Sides:
    positive_windows: _Side
    positive_runs: _Side
    benign_runs: _Side


def _share(value: FloatVector) -> Share:
    return Share(np.clip(value, 0, 1).item())


def _reached(side: _Side, thresholds: FloatVector) -> FloatVector:
    order = np.argsort(side.values, kind="stable")
    below = np.zeros(order.size + 1)
    below[1:] = np.cumsum(side.weights[order], dtype=np.float64)
    total = below[-1:]
    reached = (total - below[np.searchsorted(side.values[order], thresholds)]) / total
    return np.append(0, reached)


def _curve(positive: _Side, negative: _Side) -> _Curve:
    thresholds = np.unique(np.concatenate([positive.values, negative.values]))[::-1]
    return _Curve(_reached(negative, thresholds), _reached(positive, thresholds))


def _at_matched_rate(curve: _Curve) -> Share:
    target = study_config().evaluation.false_alert_rate
    above = np.searchsorted(curve.false_alerts, target, side="right")
    segment = slice(above - 1, above + 1)
    return Share(np.interp(target, curve.false_alerts[segment], curve.reached[segment]).item())


def _average_precision(curve: _Curve, positive: _Side, negative: _Side) -> Share:
    hits = curve.reached[1:] * positive.weights.sum(dtype=np.float64)
    misses = curve.false_alerts[1:] * negative.weights.sum(dtype=np.float64)
    steps = np.diff(curve.reached) * hits / (hits + misses)
    return _share(np.sum(steps, keepdims=True, dtype=np.float64))


def _above(side: _Side, threshold: ScoreValue) -> Share:
    alerted = np.sum(side.weights[side.values > threshold], keepdims=True, dtype=np.float64)
    return _share(alerted / side.weights.sum(dtype=np.float64))


def _ranking(sides: _Sides, windows: _Side, benign_windows: _Side) -> Mapping[Metric, Share]:
    plain = _curve(windows, benign_windows)
    area = np.trapezoid(plain.reached, plain.false_alerts)
    return {
        Metric.MATCHED_COVERAGE: _at_matched_rate(
            _curve(sides.positive_windows, sides.benign_runs)
        ),
        Metric.MATCHED_ANY_HIT: _at_matched_rate(_curve(sides.positive_runs, sides.benign_runs)),
        Metric.WINDOW_COVERAGE: _at_matched_rate(plain),
        Metric.ROC_AUC: _share(np.atleast_1d(area)),
        Metric.AVERAGE_PRECISION: _average_precision(plain, windows, benign_windows),
    }


def _no_calibration() -> Mapping[Metric, None]:
    return dict.fromkeys((Metric.FALSE_ALERTS, Metric.COVERAGE, Metric.ANY_HIT))


def _no_metrics(thresholds: Thresholds) -> FitMetrics:
    ranking: Mapping[Metric, Share | None] = dict.fromkeys(
        (
            Metric.MATCHED_COVERAGE,
            Metric.MATCHED_ANY_HIT,
            Metric.WINDOW_COVERAGE,
            Metric.ROC_AUC,
            Metric.AVERAGE_PRECISION,
        )
    )
    calibrated: dict[OperatingPoint, Mapping[Metric, Share | None]] = {
        point: _no_calibration() for point in thresholds
    }
    return {OperatingPoint.RANKING: ranking, **calibrated}


def _calibrated(sides: _Sides, threshold: ScoreValue | None) -> Mapping[Metric, Share | None]:
    if threshold is None:
        return _no_calibration()
    return {
        Metric.FALSE_ALERTS: _above(sides.benign_runs, threshold),
        Metric.COVERAGE: _above(sides.positive_windows, threshold),
        Metric.ANY_HIT: _above(sides.positive_runs, threshold),
    }


@step
def fit_metrics(
    scores: FloatVector, lengths: IntVector, benign: BoolVector, thresholds: Thresholds
) -> FitMetrics:
    if benign.all() or not benign.any():
        return _no_metrics(thresholds)
    peaks = np.maximum.reduceat(scores, np.cumsum(lengths) - lengths)
    owners = np.repeat(benign, lengths)
    positive = scores[~owners]
    sides = _Sides(
        positive_windows=_Side(positive, np.repeat(1 / lengths, lengths)[~owners]),
        positive_runs=_Side(peaks[~benign], np.ones_like(peaks[~benign])),
        benign_runs=_Side(peaks[benign], np.ones_like(peaks[benign])),
    )
    ranking = _ranking(
        sides,
        _Side(positive, np.ones_like(positive)),
        _Side(scores[owners], np.ones_like(scores[owners])),
    )
    calibrated = {point: _calibrated(sides, value) for point, value in thresholds.items()}
    return {OperatingPoint.RANKING: ranking, **calibrated}


def available_mean(values: Sequence[Share | None]) -> Share | None:
    valid = [v for v in values if v is not None]
    return Share(fmean(valid)) if valid else None
