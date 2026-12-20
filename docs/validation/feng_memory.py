"""Leave-device-out ridge transfer with source-only history selection."""

import json
from pathlib import Path

import numpy as np
from docs.validation.crowdsensing import FILTERED
from docs.validation.feng_rank import N
from docs.validation.feng_shift import DEVICES, inputs, variants

from fedcueguard.learning.calibration import calibration_threshold
from fedcueguard.types import OperatingPoint

SPANS = (8, 16, 24, 32, 64)
TARGET = 0.05


def memory(x: np.ndarray, t: np.ndarray, span: int) -> np.ndarray:
    order = t.argsort()
    out = np.empty_like(x)
    last = None
    state = np.zeros(x.shape[1])
    for i in order:
        if last is None or t[i] != last + 1:
            state.fill(0)
        state += (x[i] - state) / span
        out[i] = state
        last = t[i]
    return out


def assess(score: np.ndarray, y: np.ndarray, floor: float | None) -> dict:
    threshold = calibration_threshold(score[N : 2 * N], OperatingPoint.POPULATION_TAIL)
    if threshold is None:
        raise ValueError("Unsupported calibration")
    cut = threshold if floor is None else max(floor, threshold)
    label = y[2 * N :]
    flag = score[2 * N :] > cut
    return {
        "cut": float(cut),
        "raw_cut": float(threshold),
        "benign": int((label == 1).sum()),
        "attack": int((label > 1).sum()),
        "fpr": float(flag[label == 1].mean()),
        "hit": float(flag[label > 1].mean()),
        "condition": {str(c): float(flag[label == c].mean()) for c in np.unique(label) if c > 1},
    }


def device(d: int) -> dict:
    data = inputs(d)
    _, t, y = data
    q = variants(data, N)["rank"] - 0.5
    x = np.column_stack([q, np.abs(q)])
    x -= x[:N].mean(0)
    result = {}
    for span in SPANS:
        state = memory(x, t, span)
        for view, z in (("signed", state), ("drift", np.abs(state))):
            normal = z[N:][y[N:] == 1]
            attack = z[N:][y[N:] > 1]
            gram = normal.T @ normal / len(normal) + attack.T @ attack / len(attack)
            result[span, view] = z, gram, attack.mean(0) - normal.mean(0), y
    return result


def trial(sites: dict, train: tuple, d: int, span: tuple) -> list:
    parts = [sites[k][span] for k in train]
    gram = np.mean([v[1] for v in parts], axis=0)
    rhs = np.mean([v[2] for v in parts], axis=0)
    beta = np.linalg.solve(gram + 0.01 * np.eye(len(rhs)), rhs).astype(np.float32)
    z, _, _, y = sites[d][span]
    score = z @ beta
    return [
        {
            "device": d,
            "span": span[0],
            "view": span[1],
            "floor": floor,
            "bytes": beta.nbytes,
            **assess(score, y, floor),
        }
        for floor in (None, 0.25, 0.5)
    ]


def objective(rows: list) -> tuple:
    worst = max(v["fpr"] for v in rows)
    hits = [v["hit"] for v in rows]
    return -max(0, worst - TARGET), min(hits), np.mean(hits)


def main() -> None:
    if not FILTERED:
        raise ValueError("Use --filtered")
    sites = {d: device(d) for d in DEVICES}
    rows = []
    for d in DEVICES:
        train = tuple(i for i in DEVICES if i != d)
        inner = {}
        outer = []
        for span in sites[d]:
            for j in train:
                for v in trial(sites, tuple(k for k in train if k != j), j, span):
                    inner.setdefault((span, v["floor"]), []).append(v)
        selected = max(inner, key=lambda k: objective(inner[k]))
        for span in sites[d]:
            outer.extend(trial(sites, train, d, span))
        rows.append(
            {"device": d, "selected": selected, "inner": list(inner.values()), "outer": outer}
        )
    Path("outputs/feng_memory.json").write_text(json.dumps(rows, allow_nan=False) + chr(10))


if __name__ == "__main__":
    main()
