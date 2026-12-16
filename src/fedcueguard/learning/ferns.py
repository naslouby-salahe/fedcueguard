from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    FloatMatrix,
    FloatVector,
    Int8Vector,
    IntMatrix,
    IntVector,
    ItemCount,
    Repetition,
    Seed,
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
def cyclic_layout(active: IntVector, seed: Seed, repetition: Repetition) -> IntMatrix:
    rules = study_config().compact
    first = seed + rules.seed_offset + rules.layout_stride * repetition
    cycles = [
        active[_shifts(ItemCount(active.size), Seed(first + rules.cycle_stride * cycle))]
        for cycle in range(rules.cycles)
    ]
    return np.hstack(cycles)


def project(windows: FloatMatrix, layout: IntMatrix) -> IntMatrix:
    bits = len(layout)
    positive = np.asarray((windows > 0)[:, layout], dtype=np.int64)
    weights = np.left_shift(1, np.arange(bits, dtype=np.int64))
    return np.tensordot(positive, weights, axes=([1], [0]))


def cell_ids(codes: IntMatrix) -> IntMatrix:
    groups = len(codes.T)
    cells = 1 << study_config().compact.cell_bits
    return codes + cells * np.arange(groups, dtype=np.int64)


@step
def run_cells(ids: IntMatrix, lengths: IntVector) -> Coverage:
    groups = len(ids.T)
    total = groups << study_config().compact.cell_bits
    runs = np.repeat(np.arange(lengths.size), lengths)
    flat = np.ravel(runs[:, np.newaxis] * total + ids)
    counts = np.bincount(flat, minlength=lengths.size * total).reshape(lengths.size, total)
    share = counts / lengths[:, np.newaxis]
    return Coverage(share, np.asarray(counts > 0, dtype=np.float64))


@step
def histogram(coverage: Coverage, groups: FloatVector) -> FloatMatrix:
    positive = groups / max(1, groups.sum())
    negative = (1 - groups) / max(1, (1 - groups).sum())
    return np.stack([positive @ coverage.share, negative @ coverage.seen])


@step
def window_histogram(coverage: Coverage, groups: FloatVector) -> FloatMatrix:
    positive = groups / max(1, groups.sum())
    negative = (1 - groups) / max(1, (1 - groups).sum())
    return np.stack([positive @ coverage.share, negative @ coverage.share])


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
