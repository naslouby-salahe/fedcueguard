"""Source-only selection and network-only inference for the exploratory transfer study."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sklearn.ensemble import RandomForestClassifier

import numpy as np

from fedcueguard.datasets.external.parsing import slice_site_panels
from fedcueguard.experiment.adaptive.fit import external_adaptive_spec, fit_adaptive_model
from fedcueguard.learning.adaptive_ferns import reference_masses
from fedcueguard.protocol.detector import (
    adaptive_detector_scores,
    decode_adaptive_detector,
    encode_adaptive_detector,
)
from fedcueguard.types import (
    ExternalSite,
    ItemCount,
    Panels,
    Repetition,
    Seed,
    Switch,
    TrafficBucket,
)

BUDGET = 80
TREES = 32
LEAVES = 32


@dataclass(frozen=True)
class Provider:
    panel: Panels
    negative: np.ndarray
    target: dict[str, np.ndarray]
    check: Panels


def summarize(panel: Panels) -> np.ndarray:
    x = panel.windows
    y = np.sign(x) * np.log1p(abs(x))
    start = panel.lengths.cumsum() - panel.lengths
    avg = np.add.reduceat(y, start) / panel.lengths[:, None]
    variance = np.add.reduceat(y * y, start) / panel.lengths[:, None] - avg * avg
    return np.column_stack(
        (
            avg,
            variance,
            np.maximum.reduceat(y, start),
            np.minimum.reduceat(y, start),
            np.add.reduceat((y > 0).astype(float), start) / panel.lengths[:, None],
        )
    )


def prefix(values: np.ndarray, lengths: np.ndarray) -> np.ndarray:
    """Restart at each episode. There is no access to subsequent windows."""
    if np.any(lengths <= 0) or sum(lengths) != len(values):
        raise ValueError("Invalid episode lengths")
    out = np.empty_like(values, dtype=float)
    start = 0
    for length in lengths:
        block = values[start : start + length]
        out[start : start + length] = block.cumsum() / np.arange(1, length + 1)
        start += length
    return out


def subset(site: ExternalSite, ix: np.ndarray) -> Panels:
    return slice_site_panels(site, [ItemCount(int(i)) for i in ix])


def novelty(x: np.ndarray, known: np.ndarray) -> np.ndarray:
    from sklearn.metrics.pairwise import manhattan_distances

    return manhattan_distances(x[~known], x[known]).min(axis=1)


def reference_indices(site: ExternalSite, schedule: str) -> np.ndarray:
    if schedule not in {"early", "spread"}:
        raise ValueError(schedule)
    normal = np.flatnonzero([b is TrafficBucket.BENIGN for b in site.buckets])
    if len(normal) < BUDGET:
        raise ValueError("Missing source reference")
    return (
        normal[:BUDGET]
        if schedule == "early"
        else normal[np.linspace(0, len(normal) - 1, BUDGET, dtype=int)]
    )


def provider(site: ExternalSite, index: int, schedule: str) -> Provider:
    ids = reference_indices(site, schedule)
    reserved = ids[::4]
    keep = np.ones(len(site.buckets), bool)
    keep[reserved] = False
    known = np.isin(np.flatnonzero(keep), ids)
    panel = subset(site, np.flatnonzero(keep))
    targets = {"all": ~known}
    if site.hosts is not None:
        data = summarize(panel)
        scaled = data / (data[known].std(axis=0) + 0.1)
        host = novelty(site.hosts[keep], known)
        traffic = novelty(scaled, known)
        selected = host > np.median(host)
        random = np.random.default_rng(407 + index)
        # Match the host target size exactly. Break traffic-distance ties without labels.
        order = np.lexsort((random.random(len(traffic)), -traffic))
        match = np.zeros_like(selected)
        match[order[: selected.sum()]] = True
        for name, choice in (
            ("host", selected),
            ("matched", match),
            ("traffic", traffic > np.median(traffic)),
            ("shuffled", random.permutation(selected)),
        ):
            target = np.zeros_like(known)
            target[~known] = choice
            targets[name] = target
    return Provider(panel, known, targets, subset(site, reserved))


def train_tree(source: Provider, target: str, seed: int, scope: str) -> RandomForestClassifier:
    from sklearn.ensemble import RandomForestClassifier

    features = source.panel.windows
    positive = source.target[target]
    train = source.negative | positive
    if scope == "window":
        features = np.sign(features) * np.log1p(abs(features))
        train = np.repeat(train, source.panel.lengths)
        positive = np.repeat(positive, source.panel.lengths)
    else:
        features = summarize(source.panel)
    if not positive.any():
        raise ValueError("No positive support")
    samples = min(int(train.sum()), 2 * int((train & ~positive).sum()))
    model = RandomForestClassifier(
        n_estimators=TREES,
        max_leaf_nodes=LEAVES,
        min_samples_leaf=2,
        class_weight="balanced_subsample",
        max_samples=samples,
        random_state=seed,
        n_jobs=1,
    )
    return model.fit(features[train], positive[train])


def tree_scores(models: list[RandomForestClassifier], panel: Panels, scope: str) -> np.ndarray:
    x = panel.windows
    features = np.sign(x) * np.log1p(abs(x)) if scope == "window" else summarize(panel)
    return np.mean([model.predict_proba(features)[:, 1] for model in models], axis=0)


def compact(sources: list[Provider], target: str, seed: int, offset: int) -> bytes:
    spec = external_adaptive_spec(Seed(seed), Switch(1))
    spec = replace(spec, repetition=Repetition(spec.repetition + offset))
    masses = [
        reference_masses(site.target[target].astype(float), site.negative) for site in sources
    ]
    fit = fit_adaptive_model([site.panel for site in sources], masses, spec, None)
    return encode_adaptive_detector(fit.detector, 3)


def compact_scores(data: bytes, panel: Panels) -> np.ndarray:
    return adaptive_detector_scores(decode_adaptive_detector(data), panel.windows)
