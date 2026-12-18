"""Stress tests for delayed threshold updates and DIAD evidence transforms."""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from docs.validation.context import prefix, provider
from docs.validation.robust import (
    DATA,
    Trial,
    cuts,
    evaluate,
    join,
    metrics,
    predict,
    scores,
    training,
)
from docs.validation.shift import verify

from fedcueguard.datasets.external.loader import _load_cache
from fedcueguard.experiment.studies.extensions.external import build_loso_site
from fedcueguard.learning.calibration import run_maxima
from fedcueguard.types import ExternalDataset, ItemCount, Panels

QUIET = 5
ALLOWANCE = 3


def pending(base: np.ndarray, peaks: np.ndarray, benign: np.ndarray, delay: int) -> np.ndarray:
    if delay <= 0:
        raise ValueError("Expected delayed feedback")
    result = base.copy()
    start = np.maximum(0, np.arange(len(peaks)) - delay)
    attacks = np.r_[0, (~benign).cumsum()]
    quiet = attacks[start] == attacks[np.maximum(0, start - QUIET)]
    alerts = np.r_[0, (peaks > base).cumsum()]
    for i in np.flatnonzero(quiet & (alerts[:-1] - alerts[start] >= ALLOWANCE)):
        result[i] = max(base[i], peaks[start[i] : i].max())
    return result


def delayed(values: np.ndarray, lengths: np.ndarray, benign: np.ndarray, count: int) -> dict:
    n = len(benign)
    peaks = run_maxima(values, lengths)
    cal = peaks[n : n + count]
    floor = peaks[n + count :].max()
    out = {}
    for delay in (10, 25, 50):
        for shuffled in (False, True):
            order = np.random.default_rng(713).permutation(n) if shuffled else np.arange(n)
            z = peaks[:n][order]
            b = benign[order]
            base = np.maximum(floor, cuts(cal, z, b, delay))
            threshold = pending(base, z, b, delay)[np.argsort(order)]
            key = ("permuted" if shuffled else "original") + f"_{delay}"
            out[key] = metrics(values[: lengths[:n].sum()], lengths[:n], benign, threshold)
    return out


def evidence(prob: np.ndarray, lengths: np.ndarray) -> dict:
    k = np.arange(1, len(prob) + 1) - np.repeat(lengths.cumsum() - lengths, lengths)
    log = -np.log(1.001 - prob)
    odds = log + np.log(prob + 0.001)
    return {
        name: prefix(value, lengths) * (k / (k + prior))
        for name, value, prior in (
            ("log_half", log, 0.5),
            ("log_two", log, 2),
            ("odds", odds, 1),
            ("odds_two", odds, 2),
            ("square", log**2, 1),
        )
    }


def run(trial: Trial) -> list[dict]:
    cohort = _load_cache(Path(f"outputs/cache/{trial.dataset}.npz"), ExternalDataset(trial.dataset))
    rec = build_loso_site(cohort, ItemCount(trial.site))
    peers = [
        provider(s, i + 100 * trial.repeat, trial.schedule)
        for i, s in enumerate(cohort.sites)
        if i != trial.site
    ]
    cal = rec.cal_panel
    count = len(cal.lengths) // 2
    split = cal.lengths[:count].sum()
    held = Panels(cal.windows[split:], cal.lengths[count:])
    panel = join([rec.test_panel, held, *(s.check for s in peers)])
    rows = []
    for target in ("host", "traffic", "shuffled") if trial.dataset == "ton_iot" else ("all",):
        data = [training(s, target) for s in peers]
        data.append((cal.windows[:split], np.zeros(split, bool), np.ones(split)))
        pred = predict(data, panel, 41 + trial.site + 100 * trial.repeat)
        if target == "all":
            variants = evidence(pred, panel.lengths)
            scorer = evaluate
        else:
            variants = {"pending": scores(pred, panel.lengths)["damped"]}
            scorer = delayed
        for method, values in variants.items():
            report = scorer(values, panel.lengths, rec.test_ben, len(held.lengths))
            rows.append({**vars(trial), "target": target, "method": method, "metrics": report})
    print(trial, flush=True)
    return rows


if __name__ == "__main__":
    markers = {name: verify(name) for name in DATA}
    jobs = [
        Trial(d, s, r, i)
        for d in reversed(DATA)
        for r in range(5)
        for s in ("early", "spread")
        for i in range(4)
    ]
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = [row for block in pool.map(run, jobs) for row in block]
    Path("outputs/stability.json").write_text(
        json.dumps({"cache": markers, "rows": rows}, indent=2, allow_nan=False) + "\n"
    )
