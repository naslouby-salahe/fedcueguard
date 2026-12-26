import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.learning.ferns import (
    Coverage,
    active_columns,
    cell_ids,
    cycles_layout,
    evidence_weights,
    histogram,
    project,
    quantize,
    run_cells,
    score_windows,
)
from fedcueguard.types import (
    BoolMatrix,
    BoolVector,
    ByteCount,
    ColumnIndex,
    FloatMatrix,
    FloatVector,
    IntMatrix,
    IntVector,
    ItemCount,
    Panels,
    Repetition,
    Seed,
    Share,
    Smoothing,
    StabilityPenalty,
    Switch,
    ThresholdValue,
    WireFormat,
)


@dataclass(frozen=True, slots=True)
class AdaptiveTest:
    column: ColumnIndex
    threshold: ThresholdValue


@dataclass(frozen=True, slots=True)
class DiscoverySpec:
    max_tests: ItemCount
    max_per_column: ItemCount
    stability_penalty: StabilityPenalty
    keep_base: Switch


@dataclass(frozen=True, slots=True)
class EpisodeMasses:
    positive: FloatVector
    negative: FloatVector


def masses_from_groups(groups: FloatVector) -> EpisodeMasses:
    return EpisodeMasses(groups, 1 - groups)


def reference_masses(groups: FloatVector, reference: BoolVector) -> EpisodeMasses:
    known = np.asarray(reference, dtype=np.float64)
    return EpisodeMasses(np.asarray(groups * (1 - known), dtype=np.float64), known)


@dataclass(frozen=True, slots=True)
class CandidateStats:
    positive: FloatMatrix
    negative: FloatMatrix


def _mean_site_quantiles(
    panels: Sequence[Panels], dim: ItemCount, q_grid: FloatVector
) -> FloatMatrix:
    min_samples = study_config().adaptive.min_positive_samples
    per_site: list[FloatMatrix] = []
    for panel in panels:
        rows: list[FloatVector] = []
        for col in range(dim):
            positive = panel.windows[:, col][panel.windows[:, col] > 0]
            if len(positive) >= min_samples:
                rows.append(np.quantile(positive, q_grid))
            else:
                rows.append(np.zeros(len(q_grid), dtype=np.float64))
        per_site.append(np.stack(rows))
    return np.mean(np.stack(per_site), axis=0)


def _column_candidates(
    col: ColumnIndex, always_pos: Switch, avg_cuts: FloatVector
) -> list[AdaptiveTest]:
    tie_tol = study_config().adaptive.tie_tolerance
    unique: list[ThresholdValue] = [] if always_pos else [ThresholdValue(0)]
    for idx in range(len(avg_cuts)):
        rounded = ThresholdValue(
            np.asarray([avg_cuts.item(idx)], dtype=np.float32).astype(np.float64).item(0)
        )
        if rounded > 0 and not any(abs(rounded - prev) <= tie_tol for prev in unique):
            unique.append(rounded)
    return [AdaptiveTest(col, threshold) for threshold in unique]


def _candidate_thresholds(
    panels: Sequence[Panels],
    q_grid: FloatVector,
) -> tuple[tuple[AdaptiveTest, ...], tuple[ColumnIndex, ...]]:
    dim = ItemCount(len(panels[0].windows.T))
    pos_flags: BoolMatrix = np.stack([np.any(p.windows > 0, axis=0) for p in panels])
    all_flags: BoolMatrix = np.stack([np.all(p.windows > 0, axis=0) for p in panels])
    seen: BoolVector = np.any(pos_flags, axis=0)
    always: BoolVector = np.all(all_flags, axis=0)
    base_indices: IntVector = np.asarray(np.flatnonzero(seen & ~always), dtype=np.int64)
    base_cols = tuple(ColumnIndex(base_indices.item(i)) for i in range(len(base_indices)))
    site_cuts = _mean_site_quantiles(panels, dim, q_grid)
    candidates: list[AdaptiveTest] = []
    for col in range(dim):
        if seen.item(col):
            candidates.extend(
                _column_candidates(
                    ColumnIndex(col),
                    Switch(always.item(col)),
                    np.asarray(site_cuts[col, :], dtype=np.float64),
                )
            )
    return tuple(candidates), base_cols


def _weighted_rates(
    panel: Panels, weights: FloatVector, candidates: Sequence[AdaptiveTest]
) -> FloatVector:
    total_w = np.asarray(np.sum(weights, dtype=np.float64), dtype=np.float64).item(0)
    norm: FloatVector = weights / max(1, total_w)
    starts = np.cumsum(panel.lengths) - panel.lengths
    return np.array(
        [
            norm
            @ (
                np.add.reduceat(
                    (panel.windows[:, t.column] > t.threshold).astype(np.float64),
                    starts,
                )
                / panel.lengths
            )
            for t in candidates
        ],
        dtype=np.float64,
    )


def _candidate_site_rates(
    panels: Sequence[Panels],
    masses: Sequence[EpisodeMasses],
    candidates: Sequence[AdaptiveTest],
) -> CandidateStats:
    pos_rows = [
        _weighted_rates(p, m.positive, candidates) for p, m in zip(panels, masses, strict=True)
    ]
    neg_rows = [
        _weighted_rates(p, m.negative, candidates) for p, m in zip(panels, masses, strict=True)
    ]
    return CandidateStats(np.stack(pos_rows), np.stack(neg_rows))


def _score_candidates(stats: CandidateStats, penalty: StabilityPenalty) -> FloatVector:
    rules = study_config().adaptive
    pp_mean = stats.positive.mean(axis=0)
    pn_mean = stats.negative.mean(axis=0)
    pp_std = stats.positive.std(axis=0)
    pn_std = stats.negative.std(axis=0)
    diff = np.abs(pp_mean - pn_mean)
    variance = np.maximum(
        rules.var_floor,
        (pp_mean * (1 - pp_mean) + pn_mean * (1 - pn_mean)) / 2,
    )
    score = (diff / np.sqrt(variance)) * diff - penalty * (pn_std + pp_std / 2)
    active = (np.maximum(pp_mean, pn_mean) > rules.rate_floor) & (
        np.minimum(pp_mean, pn_mean) < 1 - rules.rate_floor
    )
    return np.where(active, score, -np.inf)


def _fill_remaining(
    selected: list[AdaptiveTest],
    counts: dict[ColumnIndex, ItemCount],
    ranked: Sequence[AdaptiveTest],
    spec: DiscoverySpec,
) -> tuple[AdaptiveTest, ...]:
    used = set(selected)
    for candidate in ranked:
        if len(selected) >= spec.max_tests:
            break
        col_used = counts.get(candidate.column, ItemCount(0))
        if candidate in used or col_used >= spec.max_per_column:
            continue
        selected.append(candidate)
        used.add(candidate)
        counts[candidate.column] = ItemCount(col_used + 1)
    return tuple(selected)


def _ranked_positive(
    candidates: Sequence[AdaptiveTest], scores: FloatVector
) -> tuple[AdaptiveTest, ...]:
    order: IntVector = np.asarray(np.argsort(-scores), dtype=np.int64)
    ranked: list[AdaptiveTest] = []
    for pos in range(len(order)):
        idx = order.item(pos)
        score = scores.item(idx)
        if np.isfinite(score) and score > 0:
            ranked.append(candidates[idx])
    return tuple(ranked)


def _select_with_base(
    candidates: Sequence[AdaptiveTest],
    base_cols: Sequence[ColumnIndex],
    scores: FloatVector,
    spec: DiscoverySpec,
) -> tuple[AdaptiveTest, ...]:
    selected = [AdaptiveTest(col, ThresholdValue(0)) for col in base_cols]
    counts: dict[ColumnIndex, ItemCount] = {col: ItemCount(1) for col in base_cols}
    return _fill_remaining(selected, counts, _ranked_positive(candidates, scores), spec)


def _select_diverse(
    candidates: Sequence[AdaptiveTest],
    scores: FloatVector,
    spec: DiscoverySpec,
) -> tuple[AdaptiveTest, ...]:
    best_per_col: dict[ColumnIndex, ItemCount] = {}
    for idx, candidate in enumerate(candidates):
        score = scores.item(idx)
        if not np.isfinite(score):
            continue
        prev = best_per_col.get(candidate.column)
        if prev is None or score > scores.item(prev):
            best_per_col[candidate.column] = ItemCount(idx)
    first_round = sorted(best_per_col.values(), key=lambda i: -scores.item(i))[: spec.max_tests]
    selected = [candidates[i] for i in first_round]
    counts: dict[ColumnIndex, ItemCount] = {t.column: ItemCount(1) for t in selected}
    return _fill_remaining(selected, counts, _ranked_positive(candidates, scores), spec)


@dataclass(frozen=True, slots=True)
class Discovery:
    tests: tuple[AdaptiveTest, ...]
    uplink: ByteCount
    downlink: ByteCount


def _test_bytes(count: ItemCount) -> ByteCount:
    entry = np.dtype(WireFormat.COLUMN).itemsize + np.dtype(WireFormat.SINGLE).itemsize
    return ByteCount(np.dtype(WireFormat.COUNT).itemsize + count * entry)


def discover_with_cost(
    panels: Sequence[Panels],
    masses: Sequence[EpisodeMasses],
    spec: DiscoverySpec,
    single_cut: Switch,
) -> Discovery:
    rules = study_config().adaptive
    grid = (
        np.array([np.mean([rules.quantile_low, rules.quantile_high])])
        if single_cut
        else np.linspace(rules.quantile_low, rules.quantile_high, rules.quantile_points)
    )
    candidates, base_cols = _candidate_thresholds(panels, grid)
    stats = _candidate_site_rates(panels, masses, candidates)
    scores = _score_candidates(stats, spec.stability_penalty)
    use_base = spec.keep_base == 1 and rules.min_base_columns <= len(base_cols) <= spec.max_tests
    tests = (
        _select_with_base(candidates, base_cols, scores, spec)
        if use_base
        else _select_diverse(candidates, scores, spec)
    )
    quantiles = len(panels) * len(panels[0].windows.T) * grid.nbytes
    rates = stats.positive.nbytes + stats.negative.nbytes
    lists = _test_bytes(ItemCount(len(candidates))) + _test_bytes(ItemCount(len(tests)))
    return Discovery(tests, ByteCount(quantiles + rates), ByteCount(len(panels) * lists))


def project_tests(
    windows: FloatMatrix,
    tests: Sequence[AdaptiveTest],
    layout: IntMatrix,
) -> IntMatrix:
    cols = np.array([t.column for t in tests], dtype=np.int64)
    thresholds = np.array([t.threshold for t in tests], dtype=np.float32)
    bits = windows[:, cols] > thresholds
    codes = np.zeros((len(layout.T), len(windows)), dtype=np.int64)
    for row in reversed(range(len(layout))):
        codes <<= 1
        codes |= bits[:, layout[row]].T
    return np.asarray(codes.T, dtype=np.int64)


def invariant_pooled_summary(summaries: Sequence[FloatMatrix], worst_mix: Share) -> FloatMatrix:
    pooled = np.zeros_like(summaries[0], dtype=np.float64)
    pos_rows: list[FloatVector] = [s[0] for s in summaries]
    neg_rows: list[FloatVector] = [s[1] for s in summaries]
    pooled[0] = np.mean(pos_rows, axis=0, dtype=np.float64)
    mean_neg: FloatVector = np.asarray(
        np.mean(neg_rows, axis=0, dtype=np.float64), dtype=np.float64
    )
    max_neg: FloatVector = np.asarray(np.max(neg_rows, axis=0), dtype=np.float64)
    pooled[1] = (1 - worst_mix) * mean_neg + worst_mix * max_neg if worst_mix > 0 else mean_neg
    return pooled


def weighted_histogram(
    coverage: Coverage, masses: EpisodeMasses, weights: FloatVector
) -> FloatMatrix:
    floor = study_config().adaptive.var_floor
    positive = masses.positive * weights
    negative = masses.negative * weights
    result = np.zeros((2, coverage.cells))
    result[0, coverage.occupied] = (positive / max(floor, positive.sum())) @ coverage.share
    result[1, coverage.occupied] = (negative / max(floor, negative.sum())) @ coverage.seen
    return result


def adaptive_evidence(summary: FloatMatrix, smoothing: Smoothing) -> FloatVector:
    evidence = np.log((summary[0, :] + smoothing) / (summary[1, :] + smoothing))
    return np.asarray(np.asarray(evidence, dtype=np.float32), dtype=np.float64)


def boosted_episode_weights(
    panels: Panels, masses: EpisodeMasses, scores: FloatVector
) -> FloatVector:
    rules = study_config().adaptive
    groups = masses.positive / np.maximum(rules.var_floor, masses.positive + masses.negative)
    starts = np.cumsum(panels.lengths) - panels.lengths
    peaks = np.maximum.reduceat(scores, starts)
    clipped = np.clip(peaks, -rules.logit_clip, rules.logit_clip)
    prob = 1 / (1 + np.exp(-clipped))
    residual = rules.boost_floor + np.abs(groups - prob)
    return np.asarray((1 - rules.boost_eta) + rules.boost_eta * residual, dtype=np.float64)


def _gather_episodes(panels: Panels, starts: IntVector, indices: IntVector) -> Panels:
    slices: list[FloatMatrix] = []
    for pos in range(len(indices)):
        ep = indices.item(pos)
        begin = starts.item(ep)
        slices.append(panels.windows[begin : begin + panels.lengths.item(ep)])
    return Panels(np.concatenate(slices, axis=0), panels.lengths[indices])


def _oof_fold_peaks(
    panels: Panels, layout: IntMatrix, groups: FloatVector, seed: Seed
) -> FloatVector:
    total = len(panels.lengths)
    perm: IntVector = np.asarray(np.random.default_rng(seed).permutation(total), dtype=np.int64)
    half = total // 2
    starts: IntVector = np.asarray(np.cumsum(panels.lengths) - panels.lengths, dtype=np.int64)
    peaks = np.zeros(total, dtype=np.float64)
    for ep_a, ep_b in ((perm[:half], perm[half:]), (perm[half:], perm[:half])):
        fold_a = _gather_episodes(panels, starts, ep_a)
        fold_b = _gather_episodes(panels, starts, ep_b)
        cov_a = run_cells(cell_ids(project(fold_a.windows, layout)), fold_a.lengths)
        levels_a = quantize(evidence_weights(histogram(cov_a, groups[ep_a])))
        scores_b = score_windows(cell_ids(project(fold_b.windows, layout)), levels_a.values())
        starts_b = np.cumsum(fold_b.lengths) - fold_b.lengths
        peaks[ep_b] = np.maximum.reduceat(scores_b, starts_b)
    return peaks


def _split_target_masks(
    target: FloatVector,
) -> tuple[BoolVector, BoolVector] | None:
    rules = study_config().adaptive
    low_cut = np.asarray(np.quantile(target, rules.oof_low_quantile), dtype=np.float64).item(0)
    high_cut = np.asarray(np.quantile(target, rules.oof_high_quantile), dtype=np.float64).item(0)
    low: BoolVector = np.asarray(target <= low_cut, dtype=np.bool_)
    high: BoolVector = np.asarray(
        target >= high_cut if high_cut > low_cut else target > low_cut, dtype=np.bool_
    )
    if not np.any(low) or not np.any(high):
        return None
    return low, high


def _contrast_score(peaks: FloatVector, low: BoolVector, high: BoolVector) -> ThresholdValue:
    std_val = np.asarray(np.std(peaks, dtype=np.float64), dtype=np.float64).item(0)
    spread = max(study_config().adaptive.var_floor, std_val)
    high_mean = np.asarray(np.mean(peaks[high], dtype=np.float64), dtype=np.float64).item(0)
    low_mean = np.asarray(np.mean(peaks[low], dtype=np.float64), dtype=np.float64).item(0)
    return ThresholdValue((high_mean - low_mean) / spread)


def evaluate_oof_utility(
    panels: Panels,
    candidate: FloatVector,
    fallback: FloatVector,
    seed: Seed,
) -> FloatVector:
    rules = study_config().adaptive
    active = active_columns([panels.windows])
    masks = _split_target_masks(fallback)
    if len(active) < 1 or masks is None:
        return fallback
    low, high = masks
    layout = active[
        cycles_layout(np.arange(len(active), dtype=np.int64), seed, Repetition(0), rules.oof_cycles)
    ]
    consensus = np.minimum(candidate, fallback)
    sep_cand = _contrast_score(_oof_fold_peaks(panels, layout, candidate, seed), low, high)
    sep_cons = _contrast_score(_oof_fold_peaks(panels, layout, consensus, seed), low, high)
    sep_fall = _contrast_score(_oof_fold_peaks(panels, layout, fallback, seed), low, high)
    best = max(sep_cand, sep_cons, sep_fall)
    if sep_cand >= best - rules.oof_margin and sep_cand >= sep_fall - rules.oof_margin:
        return candidate
    if sep_cons > sep_fall:
        return consensus
    return fallback


def disjoint_local_adapt(
    summary: FloatMatrix,
    calibration: Panels,
    tests: Sequence[AdaptiveTest],
    layout: IntMatrix,
) -> tuple[FloatMatrix, Panels]:
    rules = study_config().adaptive
    total = len(calibration.lengths)
    if total < rules.min_adapt_runs or rules.local_adapt_weight <= 0:
        return summary.copy(), calibration
    limit = total - rules.min_strict_runs
    adapt_runs = min(math.floor(total * rules.local_adapt_fraction), limit)
    if adapt_runs < 1:
        return summary.copy(), calibration
    adapt_wins = calibration.lengths[:adapt_runs].sum()
    adapt_panel = Panels(calibration.windows[:adapt_wins], calibration.lengths[:adapt_runs])
    remaining = Panels(calibration.windows[adapt_wins:], calibration.lengths[adapt_runs:])
    codes = project_tests(adapt_panel.windows, tests, layout)
    cov = run_cells(cell_ids(codes), adapt_panel.lengths)
    local_seen = np.zeros(cov.cells, dtype=np.float64)
    local_seen[cov.occupied] = np.mean(cov.seen, axis=0)
    adapted = summary.copy()
    adapted[1] = (1 - rules.local_adapt_weight) * adapted[1] + rules.local_adapt_weight * local_seen
    return adapted, remaining
