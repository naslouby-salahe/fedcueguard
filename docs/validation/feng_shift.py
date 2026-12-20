"""Feng endpoint-only controls. Trusted adaptation precedes disjoint benign calibration."""

import json
from pathlib import Path

import numpy as np
from docs.validation.crowdsensing import ROOT, arrays

from fedcueguard.learning.calibration import calibration_threshold
from fedcueguard.types import OperatingPoint

DEVICES = range(1, 9)


def history(x: np.ndarray, t: np.ndarray, width: int) -> np.ndarray:
    order = t.argsort()
    sorted_t = t[order]
    idx = np.arange(len(t))
    reset = np.maximum.accumulate(np.where(np.r_[True, np.diff(sorted_t) != 1], idx, 0))
    start = np.maximum(reset, idx - width + 1)
    sums = np.vstack([np.zeros(x.shape[1]), x[order].cumsum(0)])
    out = np.empty_like(x)
    out[order] = (sums[1:] - sums[start]) / (idx - start + 1)[:, None]
    return out


def inputs(d: int) -> tuple:
    _, _, y, ok, parts = arrays(d)
    t = np.concatenate([p[0] for p in parts])[ok]
    extra = np.vstack([np.load(ROOT / f"burst_{d}_{c}.npy") for c in range(1, 10)])[ok]
    x = np.vstack([np.load(ROOT / f"site_filtered_{d}_{c}.npz")["x"] for c in range(1, 10)])[ok]
    if not np.array_equal(x[:, :, 0].sum(1), extra[:, 0]):
        raise ValueError("Misaligned packets")
    return np.log1p(np.column_stack([extra, x.sum(1), x.max(1), x.std(1)])), t, y


def variants(data: tuple, n: int) -> dict:
    from sklearn.covariance import LedoitWolf

    x, t, y = data
    if np.any(y[: 2 * n] != 1) or (y == 1).sum() <= 2 * n:
        raise ValueError("Insufficient reference")
    lo, mid, hi = np.percentile(x[:n], [25, 50, 75], axis=0)
    z = np.clip((x - mid) / np.maximum(0.1, hi - lo), -10, 10)
    distance = LedoitWolf().fit(z[:n]).mahalanobis(z)
    rank = np.argsort(z[:n], axis=0)
    q = (
        np.column_stack(
            [
                np.searchsorted(col[idx], col, side="right")
                for col, idx in zip(z.T, rank.T, strict=True)
            ]
        )
        / n
    )
    return {
        "raw": x,
        "scaled": z,
        "rank": q,
        "distance": distance,
        "tail": np.abs(z).mean(1),
        **{f"context{w}": np.column_stack([z, history(z, t, w)]) for w in (4, 16)},
    }


def evaluate(score: np.ndarray, y: np.ndarray, n: int) -> dict:
    cal = score[n : 2 * n]
    cut = calibration_threshold(cal, OperatingPoint.POPULATION_TAIL)
    if cut is None:
        raise ValueError("Unsupported")
    flag = score[2 * n :] > cut
    label = y[2 * n :]
    return {
        "cut": float(cut),
        "benign": int((label == 1).sum()),
        "attack": int((label > 1).sum()),
        "fpr": float(flag[label == 1].mean()),
        "hit": float(flag[label > 1].mean()),
        "condition": {str(c): float(flag[label == c].mean()) for c in np.unique(label) if c > 1},
    }


def main() -> None:
    from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier

    data = {d: inputs(d) for d in DEVICES}
    rows = []
    for n in (60, 120):
        views = {d: variants(v, n) for d, v in data.items()}
        for d in DEVICES:
            other = [i for i in DEVICES if i != d]
            y = np.concatenate([data[i][-1][n:] > 1 for i in other])
            scores = {}
            for name, test in views[d].items():
                if test.ndim == 1:
                    scores[name] = test
                    continue
                train = np.vstack([views[i][name][n:] for i in other])
                for key, clf in (
                    (
                        "boost",
                        HistGradientBoostingClassifier(
                            max_iter=60,
                            max_leaf_nodes=15,
                            early_stopping=False,
                            random_state=42,
                            class_weight="balanced",
                        ),
                    ),
                    (
                        "trees",
                        ExtraTreesClassifier(
                            n_estimators=40, max_depth=12, class_weight="balanced", random_state=42
                        ),
                    ),
                ):
                    scores[key + "_" + name] = clf.fit(train, y).predict_proba(test)[:, 1]
            for key, score in scores.items():
                rows.append(
                    {"device": d, "reference": n, "method": key, **evaluate(score, data[d][-1], n)}
                )
            print(n, d, flush=True)
    Path("outputs/feng_shift.json").write_text(json.dumps(rows, allow_nan=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
