from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    BoolMatrix,
    CycleCount,
    FeatureCut,
    FloatMatrix,
    FloatVector,
    Int8Vector,
    IntMatrix,
    IntVector,
    ItemCount,
    MixtureShare,
    Repetition,
    Seed,
    Share,
)


@dataclass(frozen=True, slots=True)
class Quantized:
    scale: np.float32
    codes: Int8Vector

    def values(self) -> FloatVector:
        return np.asarray(self.codes * self.scale, dtype=np.float64)


@dataclass(frozen=True, slots=True)
class Coverage:
    share: FloatMatrix
    seen: FloatMatrix
    occupied: IntVector
    cells: ItemCount

    def summarize(self, groups: FloatVector, negative_mass: FloatMatrix) -> FloatMatrix:
        positive = groups / max(1, groups.sum())
        negative = (1 - groups) / max(1, (1 - groups).sum())
        result = np.zeros((2, self.cells))
        result[0, self.occupied] = positive @ self.share
        result[1, self.occupied] = negative @ negative_mass
        return result


@step
def active_columns(sites: Sequence[FloatMatrix]) -> IntVector:
    positive = np.stack([np.any(site > 0, axis=0) for site in sites])
    seen = np.any(positive, axis=0)
    always = np.all(np.stack([np.all(site > 0, axis=0) for site in sites]), axis=0)
    return np.asarray(np.flatnonzero(seen & ~always), dtype=np.int64)


def _shifts(count: ItemCount, seed: Seed) -> IntMatrix:
    order = np.random.default_rng(seed).permutation(count)
    return np.stack([np.roll(order, shift) for shift in range(study_config().compact.cell_bits)])


@step
def cycles_layout(
    active: IntVector, seed: Seed, repetition: Repetition, cycles: CycleCount
) -> IntMatrix:
    rules = study_config().compact
    first = seed + rules.seed_offset + rules.layout_stride * repetition
    built = [
        active[_shifts(ItemCount(active.size), Seed(first + rules.cycle_stride * cycle))]
        for cycle in range(cycles)
    ]
    return np.hstack(built)


@step
def cyclic_layout(active: IntVector, seed: Seed, repetition: Repetition) -> IntMatrix:
    return cycles_layout(active, seed, repetition, study_config().compact.cycles)


def quantile_cuts(windows: FloatMatrix, cut: FeatureCut) -> BoolMatrix:
    if cut is FeatureCut.POSITIVE:
        return np.greater(windows, 0)
    rules = study_config().profiles
    levels = rules.median_quantiles if cut is FeatureCut.MEDIAN else rules.quartile_quantiles
    columns = [windows > np.quantile(windows, level, axis=0) for level in levels]
    return np.hstack(columns)


def project(windows: FloatMatrix, layout: IntMatrix) -> IntMatrix:
    positive = windows > 0
    codes = np.zeros((len(layout.T), len(windows)), dtype=np.int64)
    for index in reversed(range(len(layout))):
        codes <<= 1
        codes |= positive[:, layout[index, :]].T
    return codes.T


def project_with_cuts(windows: FloatMatrix, layout: IntMatrix, cut: FeatureCut) -> IntMatrix:
    if cut is FeatureCut.POSITIVE:
        return project(windows, layout)
    indicators = quantile_cuts(windows, cut)
    codes = np.zeros((len(layout.T), len(windows)), dtype=np.int64)
    for index in reversed(range(len(layout))):
        codes <<= 1
        codes |= indicators[:, layout[index, :]].T
    return codes.T


def cell_ids(codes: IntMatrix) -> IntMatrix:
    groups = len(codes.T)
    cells = 1 << study_config().compact.cell_bits
    return codes + cells * np.arange(groups, dtype=np.int64)


@step
def run_cells(ids: IntMatrix, lengths: IntVector) -> Coverage:
    groups = len(ids.T)
    total = groups << study_config().compact.cell_bits
    runs = np.repeat(np.arange(lengths.size), lengths)
    occupied = np.flatnonzero(np.bincount(ids.ravel()))
    index = np.zeros(total, dtype=np.int64)
    index[occupied] = np.arange(occupied.size)
    flat = np.ravel(runs[:, np.newaxis] * occupied.size + index[ids])
    counts = np.bincount(flat, minlength=lengths.size * occupied.size).reshape(lengths.size, -1)
    share = counts / lengths[:, np.newaxis]
    return Coverage(
        share,
        np.asarray(counts > 0, dtype=np.float64),
        np.asarray(occupied, dtype=np.int64),
        ItemCount(total),
    )


@step
def histogram(coverage: Coverage, groups: FloatVector) -> FloatMatrix:
    return coverage.summarize(groups, coverage.seen)


@step
def window_histogram(coverage: Coverage, groups: FloatVector) -> FloatMatrix:
    return coverage.summarize(groups, coverage.share)


@step
def mixed_histogram(
    coverage: Coverage, groups: FloatVector, exposure_share: MixtureShare
) -> FloatMatrix:
    negative = exposure_share * coverage.seen + (1 - exposure_share) * coverage.share
    return coverage.summarize(groups, negative)


@step
def adapt_negative(summary: FloatMatrix, calibration: Coverage, weight: Share) -> FloatMatrix:
    if not weight or not calibration.occupied.size:
        return summary
    local = np.zeros_like(summary[1, :])
    local[calibration.occupied] = np.mean(calibration.seen, axis=0)
    adjusted = summary.copy()
    adjusted[1, :] = (1 - weight) * summary[1, :] + weight * local
    return adjusted


def evidence_weights(summary: FloatMatrix) -> FloatVector:
    smoothing = study_config().compact.smoothing
    evidence = np.log((summary[0, :] + smoothing) / (summary[1, :] + smoothing))
    return np.asarray(np.asarray(evidence, dtype=np.float32), dtype=np.float64)


def quantize(weights: FloatVector) -> Quantized:
    levels = (1 << (study_config().compact.level_bits - 1)) - 1
    scale = np.float32(np.linalg.norm(weights, np.inf) / levels)
    codes = np.rint(weights / scale) if scale > 0 else np.zeros_like(weights)
    return Quantized(scale, codes.astype(np.int8))


def score_windows(ids: IntMatrix, weights: FloatVector) -> FloatVector:
    return np.asarray(weights[ids].mean(axis=1), dtype=np.float64)
