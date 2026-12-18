"""Exploratory LOSO experiments. Run python -m docs.validation.shift."""

import hashlib
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from docs.validation.context import (
    compact,
    compact_scores,
    prefix,
    provider,
    train_tree,
    tree_scores,
)

from fedcueguard.config import study_config
from fedcueguard.datasets.external.loader import _load_cache
from fedcueguard.experiment.studies.extensions.external import build_loso_site
from fedcueguard.learning.calibration import calibration_rank, calibration_threshold, run_maxima
from fedcueguard.runtime.reuse import fingerprint
from fedcueguard.types import ExternalDataset, ItemCount, OperatingPoint, Panels

POINT = OperatingPoint.POPULATION_TAIL
HISTORY = 100
DELAY = 25
DATA = ("ton_iot", "edge_iiotset", "cic_iot_diad_2024")


def rolling(cal: np.ndarray, peaks: np.ndarray, benign: np.ndarray) -> np.ndarray:
    rank = calibration_rank(ItemCount(HISTORY), POINT)
    if rank is None or len(cal) < HISTORY:
        raise ValueError("Insufficient history")
    history = np.concatenate((cal[-HISTORY:], peaks[benign]))
    blocks = np.lib.stride_tricks.sliding_window_view(history, HISTORY)
    prior = np.cumsum(benign) - benign
    return np.partition(blocks, rank - 1)[:, rank - 1][prior]


def evaluate(
    scores: np.ndarray, lengths: np.ndarray, benign: np.ndarray, count: int
) -> dict[str, dict[str, float]]:
    n = len(benign)
    peaks = run_maxima(scores, lengths)
    cal = peaks[n : n + count]
    floor = peaks[n + count :].max()
    local = calibration_threshold(cal, POINT)
    if local is None:
        raise ValueError("Insufficient calibration")
    stream = rolling(cal, peaks[:n], benign)
    delayed = stream[np.maximum(np.arange(n) - DELAY, 0)]
    result = {}
    lens = lengths[:n]
    for rule, threshold in (
        ("local", np.full(n, local)),
        ("peer", np.full(n, max(local, floor))),
        ("verified", stream),
        ("delayed", delayed),
        ("delayed_combined", np.maximum(delayed, floor)),
        ("combined", np.maximum(stream, floor)),
    ):
        hit = scores[: lens.sum()] > np.repeat(threshold, lens)
        fractions = np.add.reduceat(hit.astype(float), lens.cumsum() - lens) / lens
        result[rule] = {
            "coverage": fractions[~benign].mean(),
            "fpr": (fractions[benign] > 0).mean(),
            "detection": (fractions[~benign] > 0).mean(),
        }
    return result


def variants(kind: str, scores: np.ndarray, lengths: np.ndarray) -> dict:
    if kind == "episode":
        return {"episode": (scores, np.ones_like(lengths))}
    avg = prefix(scores, lengths)
    out = {kind: (scores, lengths), kind + "_prefix": (avg, lengths)}
    if kind == "forest":
        step = np.arange(1, len(scores) + 1) - np.repeat(lengths.cumsum() - lengths, lengths)
        out["forest_damped"] = (avg * (step / (step + 1)), lengths)
    return out


def run(job: tuple[str, str, str, int]) -> list[dict]:
    name, schedule, target, repeat = job
    cohort = _load_cache(Path(f"outputs/cache/{name}.npz"), ExternalDataset(name))
    sources = [provider(s, i + 100 * repeat, schedule) for i, s in enumerate(cohort.sites)]
    rows = []
    for kind in ("forest", "episode", "compact"):
        scope = "episode" if kind == "episode" else "window"
        trees = (
            []
            if kind == "compact"
            else [
                train_tree(s, target, 41 + i + 100 * repeat, scope) for i, s in enumerate(sources)
            ]
        )
        for j in range(len(sources)):
            site = build_loso_site(cohort, ItemCount(j))
            peers = [s for i, s in enumerate(sources) if i != j]
            parts = [site.test_panel, site.cal_panel, *(s.check for s in peers)]
            panel = Panels(
                np.vstack([p.windows for p in parts]), np.concatenate([p.lengths for p in parts])
            )
            if trees:
                models = [m for i, m in enumerate(trees) if i != j]
                scores = tree_scores(models, panel, scope)
                cost = {"nodes": sum(t.tree_.node_count for m in models for t in m.estimators_)}
            else:
                payload = compact(peers, target, 41 + j, repeat)
                scores = compact_scores(payload, panel)
                cost = {"bytes": len(payload)}
            for method, (values, lengths) in variants(kind, scores, panel.lengths).items():
                metrics = evaluate(values, lengths, site.test_ben, len(site.cal_panel.lengths))
                rows.append(
                    dict(
                        dataset=name,
                        schedule=schedule,
                        target=target,
                        repeat=repeat,
                        site=j,
                        method=method,
                        metrics=metrics,
                        **cost,
                    )
                )
    print(job, flush=True)
    return rows


def verify(name: str) -> dict:
    path = Path(f"outputs/cache/{name}.npz")
    marker = json.loads(path.with_suffix(".digests.json").read_text())
    if marker["archive"] != hashlib.sha256(path.read_bytes()).hexdigest() or marker[
        "settings"
    ] != fingerprint(study_config()):
        raise ValueError(name)
    return marker


if __name__ == "__main__":
    markers = {name: verify(name) for name in DATA}
    jobs = [
        (name, s, t, r)
        for r in range(5)
        for s in ("spread", "early")
        for name in DATA
        for t in (
            ("all", "host", "traffic", "matched", "shuffled") if name == "ton_iot" else ("all",)
        )
    ]
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = [row for block in pool.map(run, jobs) for row in block]
    Path("outputs/shift.json").write_text(
        json.dumps({"cache": markers, "rows": rows}, indent=2, allow_nan=False) + "\n"
    )
