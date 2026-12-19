"""Stress continuous onset detection using only the benign prefix to set thresholds."""

import hashlib
import json
from pathlib import Path

import numpy as np
from docs.validation.diad_arp import (
    CLIP_HI,
    CLIP_LO,
    MARGIN,
    MIXED_PREFIX,
    MIXED_TRIALS,
    ROOT,
    SEC_PER_HOUR,
)
from docs.validation.shift import POINT

from fedcueguard.learning.calibration import calibration_threshold
from fedcueguard.learning.stream_calibration import (
    ScoredRuns,
    default_accumulator_spec,
    resettable_stream_scores,
    restart_aware_threshold,
)


def stream(values: np.ndarray) -> np.ndarray:
    x = np.clip(values, CLIP_LO, CLIP_HI).astype(np.float64)
    return resettable_stream_scores(x, default_accumulator_spec(), None)


def alerts(values: np.ndarray, threshold: float, persistence: int) -> np.ndarray:
    high = values > threshold
    hits = np.lib.stride_tricks.sliding_window_view(high, persistence).all(axis=1)
    return np.r_[np.zeros(persistence - 1, dtype=bool), hits]


def metrics(
    trials: list[np.ndarray], width: int, threshold: float, persistence: int
) -> dict[str, float | int]:
    flags = np.array([alerts(x, threshold, persistence) for x in trials])
    start, stop = MIXED_PREFIX, MIXED_PREFIX + width
    positive = flags[:, start:stop]
    clean = ~flags[:, :start].any(axis=1)
    onset = positive & ~flags[:, start - 1 : stop - 1]
    hits = onset.any(axis=1)
    return {
        "trials": len(flags),
        "prefix_alerts": int((~clean).sum()),
        "suffix_alerts": int(flags[:, stop:].any(axis=1).sum()),
        "clean_trials": int(clean.sum()),
        "clean_hits": int((clean & hits).sum()),
        "new_onsets": int(hits.sum()),
        "hit_rate": float(hits.mean()),
        "coverage": float(positive.mean()),
        "ttf_sum": int((1 + onset[hits].argmax(axis=1)).sum()),
    }


def evaluate(
    scores: tuple[np.ndarray, np.ndarray, np.ndarray], hours: float | None, trials_limit: int
) -> list[dict]:
    p, n, c = scores
    cal = stream(c[: len(c) // 64 * 64])
    peak = cal.reshape(-1, 64).max(axis=1)
    base = float(calibration_threshold(peak, POINT)) + MARGIN
    lengths = np.full(len(cal) // 64, 64, dtype=np.int64)
    reference = ScoredRuns(np.clip(c[: len(cal)], CLIP_LO, CLIP_HI).astype(np.float64), lengths)
    threshold = restart_aware_threshold(reference, default_accumulator_spec())
    if threshold is None:
        raise ValueError("Insufficient benign reference for restart calibration")
    restart_cut = float(threshold) + MARGIN
    background = stream(n)
    rows = []
    for width in (16, 64, 128):
        size = MIXED_PREFIX * 2
        count = min(trials_limit, len(p) // width, len(n) // size)
        trials = []
        for idx in range(count):
            b = n[idx * size : (idx + 1) * size]
            a = p[idx * width : (idx + 1) * width]
            trials.append(stream(np.r_[b[:MIXED_PREFIX], a, b[MIXED_PREFIX:]]))
        for name, threshold, persistence in (
            ("baseline", base, 1),
            ("restart_aware", restart_cut, 1),
            ("positive", max(base, 0.0), 1),
            ("sustained", base, 3),
            ("cal_max", float(peak.max()) + MARGIN, 1),
            ("cal_max_sustained", float(peak.max()) + MARGIN, 3),
        ):
            flags = alerts(background, threshold, persistence)
            starts = flags & ~np.r_[False, flags[:-1]]
            rows.append(
                {
                    "policy": name,
                    "width": width,
                    "threshold": threshold,
                    "persistence": persistence,
                    "background_hours": hours,
                    "fph": float(starts.sum() / hours) if hours is not None else None,
                    "background_starts": int(starts.sum()),
                    "background_flows": len(flags),
                    "background_alert_share": float(flags.mean()),
                    **metrics(trials, width, threshold, persistence),
                }
            )
    return rows


def main() -> None:
    path = ROOT / "diad_hgb_scores.npz"
    rows = []
    with np.load(path) as cache:
        for mode in ("comp_crossfit_hgb", "comp_src_hgb"):
            for i in range(2):
                for j in range(2, 6):
                    key = f"{mode}_{i}_{j}"
                    ts = np.load(ROOT / f"comp_ts_{j}.npy")
                    hours = float((ts[-1] - ts[len(ts) // 4]) / SEC_PER_HOUR)
                    scores = tuple(cache[f"{key}_{suffix}"] for suffix in "pnc")
                    rows.extend(
                        {"mode": mode, "arp_file": i, "benign_file": j, **row}
                        for row in evaluate(scores, hours, MIXED_TRIALS)
                    )
    result = {"scores_sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "rows": rows}
    Path("outputs/continuous.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
