"""Reset the accumulator itself after negative evidence and test closely spaced attacks."""

import json
import math
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from docs.validation.recovery import OUT, ROOT, starts, stream

from fedcueguard.learning.stream_calibration import (
    default_accumulator_spec,
    step_accumulator,
    zero_accumulator_state,
)
from fedcueguard.types import ScoreValue

SPANS = (0, 2, 3, 4, 6)
PREFIX = 256
SHORT = 16


class RecoveryFilter:
    """Maintain one ARP score stream. A fast alert never feeds back into slow state."""

    def __init__(self, threshold: float, span: int = 3, *, fast: float | None = None) -> None:
        if (
            not math.isfinite(threshold)
            or span < 1
            or (fast is not None and not math.isfinite(fast))
        ):
            raise ValueError("Invalid recovery settings")
        self.threshold = threshold
        self.span = span
        self.fast = fast
        self.spec = default_accumulator_spec()
        self.state = zero_accumulator_state()
        self.streak = 0
        self.active = False

    def step(self, logit: float) -> bool:
        if not math.isfinite(logit):
            raise ValueError("Nonfinite ARP logit")
        value = ScoreValue(min(4.0, max(-2.0, logit)))
        self.streak = self.streak + 1 if self.active and value <= 0 else 0
        if self.streak >= self.span:
            self.state = zero_accumulator_state()
            self.streak = 0
        self.state, score = step_accumulator(self.state, value, self.spec)
        self.active = score > self.threshold
        return self.active or (self.fast is not None and logit > self.fast)

    def update(self, values: np.ndarray) -> np.ndarray:
        return np.fromiter((self.step(z) for z in values.tolist()), dtype=bool, count=len(values))


def rearm(raw: np.ndarray, threshold: float, span: int) -> np.ndarray:
    if not span:
        return stream(raw) > threshold
    return RecoveryFilter(threshold, span).update(raw)


def cases(p: np.ndarray, n: np.ndarray, refs: list[dict]) -> list:
    tasks = []
    for r in refs:
        w = r["width"]
        count = r["trials"]
        neg = n[: count * 512].reshape(count, 512)
        atk = p[: count * w].reshape(count, w)
        tasks.append((w, 0, np.column_stack((neg[:, :PREFIX], atk, neg[:, PREFIX:]))))
    for gap in [4, 16, 64]:
        count = refs[0]["trials"]
        neg = n[: count * 512].reshape(count, 512)
        atk = p[: count * SHORT * 2].reshape(count, SHORT * 2)
        tasks.append(
            (
                SHORT,
                gap,
                np.column_stack(
                    (
                        neg[:, :PREFIX],
                        atk[:, :SHORT],
                        neg[:, PREFIX : PREFIX + gap],
                        atk[:, SHORT:],
                        neg[:, PREFIX + gap :],
                    )
                ),
            )
        )
    return tasks


def pair(job: tuple) -> list:
    file, key, refs = job
    with np.load(file) as a:
        p, n = [a[f"{key}_{k}"] for k in "pn"]
    cut = refs[0]["threshold"]
    rows = []
    tasks = cases(p, n, refs)
    base = {}
    for span in SPANS:
        bg = rearm(n, cut, span)
        for w, gap, x in tasks:
            flags = np.stack([rearm(v, cut, span) for v in x])
            on = starts(flags)
            b = PREFIX + w
            first = on[:, PREFIX:b].any(1)
            second = on[:, b + gap : b + gap + SHORT].any(1) if gap else np.zeros(len(x), bool)
            if not span:
                base[w, gap] = first, second
                expected = next(v for v in refs if v["width"] == w)
                if not gap and (
                    first.sum() != expected["new_onsets"]
                    or flags[:, b:].any(1).sum() != expected["suffix_alerts"]
                ):
                    raise ValueError(key)
            old, old2 = base[w, gap]
            rows.append(
                {
                    "site": key,
                    "span": span,
                    "width": w,
                    "gap": gap,
                    "trials": len(x),
                    "first": int(first.sum()),
                    "lost": int((old & ~first).sum()),
                    "second": int(second.sum()),
                    "lost_second": int((old2 & ~second).sum()),
                    "both": int((first & second).sum()),
                    "attack_flows": int(flags[:, PREFIX:b].sum()),
                    "suffix_flows": int(flags[:, b : b + (gap or PREFIX)].sum()),
                    "suffix_trials": int(flags[:, b : b + (gap or PREFIX)].any(1).sum()),
                    "background_starts": int(starts(bg).sum()),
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
            for group in pool.map(pair, [(f, k, refs) for (f, k), refs in groups.items()])
            for x in group
        ]
    Path("outputs/rearm.json").write_text(json.dumps(rows, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
