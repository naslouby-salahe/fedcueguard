"""Explore adding a finite-memory path to the three-flow recovery strategy."""

import json
from collections import defaultdict
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from docs.validation.rearm import PREFIX, SHORT, RecoveryFilter, cases, rearm
from docs.validation.recovery import OUT, ROOT, cutoffs, rolling, starts, stream

FAST_CUT = 4.5
MARGINS = (0.0, 0.125, 0.25, 0.375, 0.5, 0.75, 1.0)


def candidates(x: np.ndarray, reset: np.ndarray, cuts: dict) -> Iterator[tuple[str, np.ndarray]]:
    yield "rearm3", reset
    for cutoff in (2.0, 2.5, 3.0, 3.5, 4.0):
        above = x > cutoff
        for total, required in ((1, 1), (4, 2), (8, 3), (12, 4)):
            count = np.cumsum(above, axis=-1)
            count[..., total:] -= count[..., :-total].copy()
            yield f"votes_{total}_{required}_{cutoff}", reset | (count >= required)
    for width, threshold in cuts.items():
        average = rolling(x, width)
        for margin in MARGINS:
            yield f"{width}+{margin}", reset | (average > threshold + margin)


def evaluate(job: tuple) -> list:
    path, key, refs = job
    with np.load(path) as f:
        p, n, c = [f[f"{key}_{k}"] for k in "pnc"]
    cuts = cutoffs(c)
    cut = refs[0]["threshold"]
    bg = {name: int(starts(flags).sum()) for name, flags in candidates(n, rearm(n, cut, 3), cuts)}
    rows = []
    bg["fast_4.5"] = int(starts(RecoveryFilter(cut, fast=FAST_CUT).update(n)).sum())
    trials = [("first", w, gap, x) for w, gap, x in cases(p, n, refs)]
    if key.startswith("comp"):
        # Reserve the first 40 long trials and all their prefixes. Same counts across pairs.
        validation = [{**r, "trials": 16} for r in refs]
        for segment, offset in [("last", 1), ("middle", 2)]:
            ps = len(p) - offset * 16 * 128
            ns = len(n) - offset * 16 * 512
            if ps < 40 * 128 or ns < 40 * 512:
                continue
            trials.extend((segment, w, gap, x) for w, gap, x in cases(p[ps:], n[ns:], validation))
    for segment, width, gap, x in trials:
        base = starts(np.stack([stream(v) > cut for v in x]))
        reset = np.stack([rearm(v, cut, 3) for v in x])
        fast = np.stack([RecoveryFilter(cut, fast=FAST_CUT).update(v) for v in x])
        if not np.array_equal(fast, reset | (x > FAST_CUT)):
            raise ValueError("Streaming fast path mismatch")
        checks = {"fast_4.5": fast}
        if segment == "first":
            checks.update(candidates(x, reset, cuts))
        else:
            checks["restart"] = np.stack([stream(v) > cut for v in x])
        for name, flags in checks.items():
            on = starts(flags)
            b = PREFIX + width
            first = on[:, PREFIX:b].any(1)
            second = on[:, b + gap : b + gap + SHORT].any(1) if gap else np.zeros(len(x), bool)
            rows.append(
                {
                    "site": key,
                    "policy": name,
                    "segment": segment,
                    "width": width,
                    "gap": gap,
                    "n": len(x),
                    "hits": int(first.sum()),
                    "lost": int((base[:, PREFIX:b].any(1) & ~first).sum()),
                    "second": int(second.sum()),
                    "lost_second": int((base[:, b + gap : b + gap + SHORT].any(1) & ~second).sum())
                    if gap
                    else 0,
                    "both": int((first & second).sum()),
                    "attack_flows": int(flags[:, PREFIX:b].sum()),
                    "suffix_flows": int(flags[:, b : b + (gap or PREFIX)].sum()),
                    "prior": int(flags[:, :PREFIX].any(1).sum()),
                    "background": refs[0]["background_starts"] if name == "restart" else bg[name],
                    "hours": refs[0]["background_hours"],
                }
            )
    return rows


def main() -> None:
    groups = defaultdict(list)
    for r in json.loads((OUT / "continuous.json").read_text())["rows"]:
        if r["mode"] == "comp_crossfit_hgb" and r["policy"] == "restart_aware":
            groups[
                ROOT / "diad_hgb_scores.npz", f"{r['mode']}_{r['arp_file']}_{r['benign_file']}"
            ].append(r)
    for r in json.loads((OUT / "confirmation.json").read_text())["ciciomt_2024_arp"]["continuous"]:
        if r["mode"] == "crossfit_adapted" and r["policy"] == "restart_aware":
            groups[OUT / "iomt_scores.npz", r["mode"]].append(r)
    with ProcessPoolExecutor(4) as pool:
        rows = [
            x
            for group in pool.map(evaluate, [(f, k, refs) for (f, k), refs in groups.items()])
            for x in group
        ]
    (OUT / "accelerate.json").write_text(json.dumps(rows, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
