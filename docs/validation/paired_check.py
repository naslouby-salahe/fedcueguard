"""Compare a paired fast path against the prior single-logit fast path."""

import json
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from docs.validation.long_replay import PairedFilter, StrengthFilter
from docs.validation.rearm import PREFIX, SHORT, RecoveryFilter, cases
from docs.validation.recovery import OUT, ROOT, starts

FAST_CUT = 4.5


def evaluate(job: tuple) -> list:
    path, key, refs = job
    with np.load(path) as f:
        p, n = [f[f"{key}_{k}"] for k in "pn"]
    cut = refs[0]["threshold"]
    bg = {f"paired{i}": int(starts(PairedFilter(cut, i).update(n)).sum()) for i in (1, 2, 3)}
    bg.update(
        {f"strong{i}": int(starts(StrengthFilter(cut, i).update(n)).sum()) for i in (-1, -2, -3)}
    )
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
        fast = np.stack([RecoveryFilter(cut, fast=FAST_CUT).update(v) for v in x])
        base = starts(fast)
        checks = {
            f"paired{i}": np.stack([PairedFilter(cut, i).update(v) for v in x]) for i in (1, 2, 3)
        }
        checks.update(
            {
                f"strong{i}": np.stack([StrengthFilter(cut, i).update(v) for v in x])
                for i in (-1, -2, -3)
            }
        )
        checks["fast_4.5"] = fast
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
                    "background": bg[name],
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
    (OUT / "paired_check.json").write_text(json.dumps(rows, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
