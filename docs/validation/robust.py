"""Exploratory personalized Extra Trees with delayed, verified calibration."""

import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from docs.validation.context import Provider, prefix, provider
from docs.validation.shift import POINT, verify

from fedcueguard.datasets.external.loader import _load_cache
from fedcueguard.experiment.studies.extensions.external import build_loso_site
from fedcueguard.learning.calibration import calibration_threshold, run_maxima
from fedcueguard.types import ExternalDataset, ItemCount, Panels

DATA = ("ton_iot", "cic_iot_diad_2024")
DELAYS = (0, 10, 25, 50)
MEMORY = 100
TARGETS = ("host", "traffic", "matched", "shuffled", "all", "weighted", "placebo")


@dataclass(frozen=True)
class Trial:
    dataset: str
    schedule: str
    repeat: int
    site: int


def join(parts: list[Panels]) -> Panels:
    return Panels(np.vstack([p.windows for p in parts]), np.concatenate([p.lengths for p in parts]))


def log_features(x: np.ndarray) -> np.ndarray:
    return np.sign(x) * np.log1p(abs(x))


def training(source: Provider, target: str) -> tuple:
    weighted = target in {"weighted", "placebo"}
    pos = source.target["all" if weighted else target]
    use = np.repeat(source.negative | pos, source.panel.lengths)
    weight = np.ones(len(pos))
    if weighted:
        selected = source.target["host" if target == "weighted" else "shuffled"]
        weight[selected] = 3
        weight[pos] /= weight[pos].mean()
    return (
        source.panel.windows[use],
        np.repeat(pos, source.panel.lengths)[use],
        np.repeat(weight, source.panel.lengths)[use],
    )


def predict(data: list[tuple], panel: Panels, seed: int) -> np.ndarray:
    from sklearn.ensemble import ExtraTreesClassifier

    x, y, w = (np.concatenate(items) for items in zip(*data, strict=True))
    forest = ExtraTreesClassifier(
        n_estimators=64,
        min_samples_leaf=2,
        max_leaf_nodes=128,
        class_weight="balanced_subsample",
        bootstrap=True,
        max_samples=min(len(y), 2 * int((~y).sum())),
        random_state=seed,
        n_jobs=1,
    )
    forest.fit(log_features(x), y, sample_weight=w)
    return forest.predict_proba(log_features(panel.windows))[:, 1]


def cuts(cal: np.ndarray, peaks: np.ndarray, benign: np.ndarray, delay: int) -> np.ndarray:
    if delay < 0 or len(cal) < MEMORY:
        raise ValueError("Invalid feedback history")
    values = np.concatenate((cal[-MEMORY:], peaks[benign]))
    blocks = np.lib.stride_tricks.sliding_window_view(values, MEMORY)
    end = np.maximum(0, np.arange(len(benign)) - delay)
    known = np.r_[0, benign.cumsum()][end]
    return blocks.max(1)[known]


def metrics(values: np.ndarray, lengths: np.ndarray, benign: np.ndarray, cut: np.ndarray) -> dict:
    hit = values > np.repeat(cut, lengths)
    fractions = np.add.reduceat(hit.astype(float), lengths.cumsum() - lengths) / lengths
    return {
        "coverage": float(fractions[~benign].mean()),
        "fpr": float((fractions[benign] > 0).mean()),
        "hit": float((fractions[~benign] > 0).mean()),
    }


def evaluate(values: np.ndarray, lengths: np.ndarray, benign: np.ndarray, count: int) -> dict:
    n = len(benign)
    peaks = run_maxima(values, lengths)
    cal = peaks[n : n + count]
    floor = peaks[n + count :].max()
    local = calibration_threshold(cal, POINT)
    if local is None:
        raise ValueError("Too few independent calibration episodes")
    test = values[: lengths[:n].sum()]
    thresholds = {"local": np.full(n, local), "peer": np.full(n, max(local, floor))}
    if count >= MEMORY:
        for delay in DELAYS:
            recent = cuts(cal, peaks[:n], benign, delay)
            thresholds[f"delay_{delay}"] = np.maximum(floor, recent)
            thresholds[f"recent_{delay}"] = recent
        order = np.random.default_rng(713).permutation(n)
        shuffled = cuts(cal, peaks[:n][order], benign[order], 25)
        thresholds["permuted_25"] = np.maximum(floor, shuffled[np.argsort(order)])
    return {key: metrics(test, lengths[:n], benign, cut) for key, cut in thresholds.items()}


def scores(prob: np.ndarray, lengths: np.ndarray) -> dict:
    strength = -np.log(1.001 - prob)
    k = np.arange(1, len(prob) + 1) - np.repeat(lengths.cumsum() - lengths, lengths)
    avg = prefix(strength, lengths)
    return {"mean": prefix(prob, lengths), "log": avg, "damped": avg * (k / (k + 1))}


def run(trial: Trial) -> list[dict]:
    name = trial.dataset
    cohort = _load_cache(Path(f"outputs/cache/{name}.npz"), ExternalDataset(name))
    rec = build_loso_site(cohort, ItemCount(trial.site))
    peers = [
        provider(s, i + 100 * trial.repeat, trial.schedule)
        for i, s in enumerate(cohort.sites)
        if i != trial.site
    ]
    cal = rec.cal_panel
    rows = []
    for target in TARGETS if name == "ton_iot" else ("all",):
        for personalized in (True, False):
            count = len(cal.lengths) // 2 if personalized else 0
            split = cal.lengths[:count].sum()
            data = [training(s, target) for s in peers]
            if personalized:
                data.append((cal.windows[:split], np.zeros(split, bool), np.ones(split)))
            held = Panels(cal.windows[split:], cal.lengths[count:])
            panel = join([rec.test_panel, held, *(s.check for s in peers)])
            pred = predict(data, panel, 41 + trial.site + 100 * trial.repeat)
            for method, values in scores(pred, panel.lengths).items():
                report = evaluate(values, panel.lengths, rec.test_ben, len(held.lengths))
                rows.append(
                    {
                        **vars(trial),
                        "target": target,
                        "personalized": personalized,
                        "method": method,
                        "calibration": len(held.lengths),
                        "metrics": report,
                    }
                )
    print(trial, flush=True)
    return rows


if __name__ == "__main__":
    markers = {name: verify(name) for name in DATA}
    jobs = [
        Trial(d, s, r, i)
        for r in range(5)
        for d in DATA
        for s in ("early", "spread")
        for i in range(4)
    ]
    with ProcessPoolExecutor(max_workers=4) as pool:
        results = [row for group in pool.map(run, jobs) for row in group]
    Path("outputs/robust.json").write_text(
        json.dumps({"cache": markers, "rows": results}, indent=2, allow_nan=False) + "\n"
    )
