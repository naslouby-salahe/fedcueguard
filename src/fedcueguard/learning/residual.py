from collections.abc import Sequence

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.learning.adaptive_ferns import (
    EpisodeMasses,
    masses_from_groups,
    weighted_histogram,
)
from fedcueguard.learning.ferns import Coverage
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    DataIntegrityError,
    FloatMatrix,
    FloatVector,
    FrozenRecord,
    IntVector,
    ItemCount,
    LocalVote,
    Membership,
    Panels,
    PoolDecision,
    ScoreValue,
    Seed,
)


def _program_traffic_features(panel: Panels) -> FloatMatrix:
    starts = np.cumsum(panel.lengths) - panel.lengths
    signed_log = np.sign(panel.windows) * np.log1p(np.abs(panel.windows))
    mean_log: FloatMatrix = np.add.reduceat(signed_log, starts) / panel.lengths[:, np.newaxis]
    presence = np.greater(panel.windows, 0).astype(np.float64)
    mean_bin: FloatMatrix = np.add.reduceat(presence, starts) / panel.lengths[:, np.newaxis]
    return np.hstack((mean_log, mean_bin))


@step
def crossfit_traffic_probability(panel: Panels, groups: FloatVector, seed: Seed) -> FloatVector:
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import StratifiedKFold

    compact = study_config().compact
    residual = study_config().residual
    folds = compact.teacher_folds
    labels = np.greater(groups, Membership.UNDECIDED).astype(np.int64)
    positives = np.count_nonzero(labels)
    negatives = labels.size - positives
    if positives < folds or negatives < folds:
        return np.full(labels.size, positives / max(1, labels.size), dtype=np.float64)
    features = _program_traffic_features(panel)
    splitter = StratifiedKFold(n_splits=folds, shuffle=True, random_state=seed)
    probs = np.zeros(labels.size, dtype=np.float64)
    for train_idx, val_idx in splitter.split(features, labels):
        mean = features[train_idx].mean(axis=0)
        std = np.maximum(features[train_idx].std(axis=0), compact.scale_floor)
        model = LogisticRegression(
            C=residual.logistic_c,
            max_iter=residual.logistic_iterations,
            class_weight="balanced",
        )
        model.fit((features[train_idx] - mean) / std, labels[train_idx])
        probs[val_idx] = np.asarray(
            model.predict_proba((features[val_idx] - mean) / std)[:, 1], dtype=np.float64
        )
    return probs


@step
def residual_masses(groups: FloatVector, traffic_prob: FloatVector) -> EpisodeMasses:
    floor = study_config().residual.floor
    clipped = np.clip(traffic_prob, 0, 1)
    positive = np.asarray(groups * (floor + np.square(1 - clipped)), dtype=np.float64)
    negative = np.asarray((1 - groups) * (floor + np.square(clipped)), dtype=np.float64)
    return EpisodeMasses(positive=positive, negative=negative)


@step
def weighted_exposure_histogram(coverage: Coverage, masses: EpisodeMasses) -> FloatMatrix:
    ones = np.ones(masses.positive.size, dtype=np.float64)
    return weighted_histogram(coverage, masses, ones)


@step
def pool_weighted_summaries(
    summaries: Sequence[FloatMatrix],
    positive_mass: Sequence[ScoreValue],
    negative_mass: Sequence[ScoreValue],
) -> FloatMatrix:
    if (
        not summaries
        or len(summaries) != len(positive_mass)
        or len(summaries) != len(negative_mass)
    ):
        raise DataIntegrityError("Weighted summary pooling requires matching non-empty sequences")
    floor = study_config().split.norm_floor
    pooled = np.zeros_like(summaries[0], dtype=np.float64)
    pos_total = max(floor, sum(positive_mass))
    neg_total = max(floor, sum(negative_mass))
    for summary, pos_weight, neg_weight in zip(
        summaries, positive_mass, negative_mass, strict=True
    ):
        pooled[0, :] += summary[0, :] * (pos_weight / pos_total)
        pooled[1, :] += summary[1, :] * (neg_weight / neg_total)
    return pooled


@step
def prefix_running_mean(scores: FloatVector, lengths: IntVector, damping: ItemCount) -> FloatVector:
    if np.any(lengths <= 0) or np.sum(lengths, dtype=np.int64).item() != scores.size:
        raise DataIntegrityError("Invalid episode lengths for prefix running mean")
    out = np.empty(scores.size, dtype=np.float64)
    start = 0
    for raw_length in lengths.flat:
        length = raw_length.item()
        block = scores[start : start + length]
        steps = np.arange(1, length + 1, dtype=np.float64)
        out[start : start + length] = np.cumsum(block) / (steps + damping)
        start += length
    return out


class SiteDecision(FrozenRecord):
    positive: ItemCount
    size: ItemCount
    ordinary: ScoreValue | None
    weighted: ScoreValue | None
    positive_mass: ScoreValue
    negative_mass: ScoreValue
    vote: LocalVote
    max_weight: ScoreValue


class Decision(FrozenRecord):
    sites: tuple[SiteDecision, ...]
    mode: PoolDecision


def _gap(mass: EpisodeMasses, probability: FloatVector) -> ScoreValue | None:
    if not mass.positive.sum() or not mass.negative.sum():
        return None
    return ScoreValue(
        (
            np.average(probability, weights=mass.positive)
            - np.average(probability, weights=mass.negative)
        ).item()
    )


def _vote(gap: ScoreValue | None, p: FloatVector) -> LocalVote:
    if gap is None:
        return LocalVote.EMPTY
    if not np.ptp(p):
        return LocalVote.CONSTANT
    if gap <= 0:
        return LocalVote.REVERSED
    return LocalVote.STRONG if gap > Membership.UNDECIDED else LocalVote.WEAK


def _site(g: FloatVector, p: FloatVector) -> SiteDecision:
    mass = residual_masses(g, p)
    gap = _gap(mass, p)
    return SiteDecision(
        positive=ItemCount(np.count_nonzero(g).item()),
        size=ItemCount(len(g)),
        ordinary=_gap(masses_from_groups(g), p),
        weighted=gap,
        vote=_vote(gap, p),
        positive_mass=ScoreValue(mass.positive.sum().item()),
        negative_mass=ScoreValue(mass.negative.sum().item()),
        max_weight=ScoreValue((mass.positive + mass.negative).max(initial=0).item()),
    )


def decide(pairs: Sequence[tuple[FloatVector, FloatVector]]) -> Decision:
    if not pairs:
        raise DataIntegrityError("Missing source probabilities")
    sites = tuple(_site(g, p) for g, p in pairs)
    yes = sum(x.vote is LocalVote.STRONG for x in sites)
    if 2 * yes > len(sites) and all(x.vote in (LocalVote.WEAK, LocalVote.STRONG) for x in sites):
        return Decision(sites=sites, mode=PoolDecision.ACCEPT)
    return _fallback(pairs, sites)


def _fallback(
    pairs: Sequence[tuple[FloatVector, FloatVector]], sites: tuple[SiteDecision, ...]
) -> Decision:
    folds = study_config().compact.teacher_folds
    scarce = any(0 < g.sum() <= folds and g.mean() < Membership.UNDECIDED for g, _ in pairs)
    cap = scarce and any(g.mean() > Membership.UNDECIDED for g, _ in pairs)
    return Decision(sites=sites, mode=PoolDecision.CAP if cap else PoolDecision.FALLBACK)


@step
def guarded_masses(
    pairs: Sequence[tuple[FloatVector, FloatVector]], decision: Decision | None = None
) -> list[EpisodeMasses]:
    mode = (decision or decide(pairs)).mode
    if mode is PoolDecision.ACCEPT:
        return [residual_masses(g, p) for g, p in pairs]
    if mode is PoolDecision.CAP:
        folds = study_config().compact.teacher_folds
        return [EpisodeMasses(g * (folds / max(folds, g.sum().item())), 1 - g) for g, _ in pairs]
    return [masses_from_groups(g) for g, _ in pairs]
