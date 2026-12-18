"""TON early references with causal traffic context and delayed benign feedback."""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from docs.validation.context import prefix, provider
from docs.validation.robust import DELAYS, cuts, metrics, predict, training
from docs.validation.shift import verify

from fedcueguard.datasets.external.loader import _load_cache
from fedcueguard.experiment.studies.extensions.external import build_loso_site
from fedcueguard.learning.calibration import run_maxima
from fedcueguard.types import ExternalDataset, ItemCount, Panels

NAME = "ton_iot"
PRIOR = 8
TARGETS = ("host", "matched", "traffic", "shuffled", "all", "transport")


def carry(values: np.ndarray, lengths: np.ndarray, order: np.ndarray) -> np.ndarray:
    means = prefix(values, lengths)
    complete = means[lengths.cumsum() - 1][order]
    prior = (np.r_[0.0, complete[:-1]] + np.r_[0.0, 0.0, complete][0 : len(order)]) / 2
    step = np.arange(1, len(values) + 1) - np.repeat(lengths.cumsum() - lengths, lengths)
    return (means * step + PRIOR * np.repeat(prior[np.argsort(order)], lengths)) / (step + PRIOR)


def state(x: np.ndarray, columns: tuple[str, ...]) -> np.ndarray:
    tcp = x[:, columns.index("proto_tcp")]
    partial = x[:, columns.index("state_OTH")] + x[:, columns.index("state_S0")]
    return tcp * (partial == 0)


def evaluate(
    values: np.ndarray, panels: tuple[Panels, Panels], benign: np.ndarray, seed: int
) -> dict:
    test, cal = panels
    x = values[: len(test.windows)]
    y = values[len(x) :]
    history = run_maxima(carry(y, cal.lengths, np.arange(len(cal.lengths))), cal.lengths)
    out = {}
    for mode, order in (
        ("panel", np.arange(len(benign))),
        ("permuted", np.random.default_rng(seed).permutation(len(benign))),
    ):
        z = carry(x, test.lengths, order)
        peaks = run_maxima(z, test.lengths)[order]
        for delay in DELAYS:
            threshold = cuts(history, peaks, benign[order], delay)[np.argsort(order)]
            out[f"{mode}_{delay}_bounded"] = metrics(
                z, test.lengths, benign, np.clip(threshold, 0.6, 0.65)
            )
            for floor in (0.0, 0.60, 0.65):
                out[f"{mode}_{delay}_{floor}"] = metrics(
                    z, test.lengths, benign, np.maximum(threshold, floor)
                )
        out[f"{mode}_fixed"] = metrics(
            z, test.lengths, benign, np.full(len(benign), max(0.60, history.max()))
        )
    step = np.arange(1, len(x) + 1) - np.repeat(test.lengths.cumsum() - test.lengths, test.lengths)
    fresh = prefix(x, test.lengths) * step / (step + 1)
    for floor in (0.55, 0.60, 0.65):
        out[f"reset_{floor}"] = metrics(fresh, test.lengths, benign, np.full(len(benign), floor))
    return out


def independent(
    values: np.ndarray, panels: tuple[Panels, Panels], benign: np.ndarray, seed: int
) -> dict:
    test, cal = panels
    lens = np.r_[test.lengths, cal.lengths]
    steps = np.arange(1, len(values) + 1) - np.repeat(lens.cumsum() - lens, lens)
    z = prefix(values, lens) * steps / (steps + 1.25)
    peaks = run_maxima(z, lens)
    n = len(benign)
    out = {}
    for mode, order in (
        ("panel", np.arange(n)),
        ("permuted", np.random.default_rng(seed).permutation(n)),
    ):
        for delay in DELAYS:
            cut = cuts(peaks[n:], peaks[:n][order], benign[order], delay)[np.argsort(order)]
            for floor in (0.60, 0.65):
                out[f"{mode}_{delay}_{floor}"] = metrics(
                    z[: len(test.windows)], test.lengths, benign, np.clip(cut, floor, 0.70)
                )
    return out


def run(job: tuple[int, int]) -> list[dict]:
    j, r = job
    cohort = _load_cache(Path(f"outputs/cache/{NAME}.npz"), ExternalDataset(NAME))
    peers = [provider(s, i + 100 * r, "early") for i, s in enumerate(cohort.sites) if i != j]
    rec = build_loso_site(cohort, ItemCount(j))
    parts = rec.test_panel, rec.cal_panel
    panel = Panels(
        np.vstack([p.windows for p in parts]), np.concatenate([p.lengths for p in parts])
    )
    gate = state(panel.windows, cohort.columns)
    reject = panel.windows[:, cohort.columns.index("state_REJ")]
    unfinished = panel.windows[:, cohort.columns.index("proto_tcp")] * (
        1 - panel.windows[:, cohort.columns.index("state_SF")]
    )
    rows = []
    for target in TARGETS:
        if target == "transport":
            pred = np.ones(len(gate))
        else:
            pred = predict([training(p, target) for p in peers], panel, 41 + j + 100 * r)
        for name, z in (
            ("mixed", gate * (0.5 + 0.5 * pred)),
            ("learner", pred),
            ("reset", gate * (0.5 + 0.5 * pred) + 0.5 * unfinished),
            ("reset_strict", gate * pred + 0.5 * unfinished),
            ("response", gate * (0.5 + 0.5 * pred) + 0.5 * reject),
        ):
            if name == "learner" and target == "transport":
                continue
            rows.append(
                {
                    "site": j,
                    "repeat": r,
                    "target": target,
                    "method": name,
                    "metrics": (independent if name.startswith("reset") else evaluate)(
                        z, parts, rec.test_ben, 713 + r
                    ),
                }
            )
    print(job, flush=True)
    return rows


if __name__ == "__main__":
    marker = verify(NAME)
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = [
            row
            for block in pool.map(run, [(j, r) for r in range(5) for j in range(4)])
            for row in block
        ]
    Path("outputs/horizon.json").write_text(
        json.dumps({"cache": marker, "rows": rows}, indent=2, allow_nan=False) + "\n"
    )
