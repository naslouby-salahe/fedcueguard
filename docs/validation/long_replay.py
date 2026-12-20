"""One causal pass across a recording with regularly interleaved attack blocks."""

import json
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from docs.validation.rearm import RecoveryFilter
from docs.validation.recovery import OUT, ROOT, rolling, starts, stream

STRIDE = 512
PAIR = 3.5
FAST = 4.5


def splice(n: np.ndarray, p: np.ndarray, width: int) -> tuple[np.ndarray, np.ndarray]:
    count = min(len(n) // STRIDE, len(p) // width)
    left = np.linspace(0, len(p) - width, count, dtype=int)
    offset = np.arange(count) * STRIDE + STRIDE // 2
    pos = offset[:, None] + width * np.arange(count)[:, None] + np.arange(width)
    x = np.empty(len(n) + count * width)
    mask = np.ones(len(x), bool)
    mask[pos] = False
    x[mask] = n
    x[pos] = p[left[:, None] + np.arange(width)]
    return x, pos


def settings(c: np.ndarray) -> dict:
    return {w: np.max(rolling(c, w)) for w in (2, 4, 8, 16)}


class PairedFilter:
    """Add a two-flow confirmation to the single high-logit path."""

    def __init__(self, cut: float, span: int = 3) -> None:
        self.core = RecoveryFilter(cut, span, fast=FAST)
        self.previous = False

    def step(self, value: float) -> bool:
        flag = self.core.step(value)
        high = value > PAIR
        alert = flag or (high and self.previous)
        self.previous = high
        return alert

    def update(self, x: np.ndarray) -> np.ndarray:
        return np.fromiter((self.step(z) for z in x.tolist()), dtype=bool, count=len(x))


class StrengthFilter(PairedFilter):
    """Shorten a reset only for two consecutive strongly negative observations."""

    def __init__(self, cut: float, bound: float) -> None:
        super().__init__(cut)
        self.bound = bound
        self.low = False

    def step(self, value: float) -> bool:
        low = value <= self.bound
        self.core.span = 2 if low and self.low else 3
        flag = super().step(value)
        self.low = low
        return flag


def paths(x: np.ndarray, cut: float, ref: tuple) -> Iterator:
    c, limits = ref
    yield "restart", stream(x) > cut
    slow = RecoveryFilter(cut).update(x)
    fast = slow | (x > FAST)
    yield "fast", fast
    for span in (1, 2, 3):
        yield f"paired{span}", PairedFilter(cut, span).update(x)
    for bound in (-1, -2, -3):
        yield f"strong{bound}", StrengthFilter(cut, bound).update(x)
    yield "reset", slow
    for margin in (0, 0.25, 0.5, 1.0):
        adaptive = slow | (x > max(3.0, c.max() + margin))
        yield f"peak{margin}", adaptive
        longer = fast.copy()
        for w, t in limits.items():
            longer |= rolling(x, w) > t + margin
        yield f"scan{margin}", longer
    for threshold in (2.0, 2.5, 3.0, 3.5, 4.0):
        above = x > threshold
        for w, minimum in ((2, 2), (4, 2), (8, 3)):
            counts = above.cumsum()
            counts[w:] -= counts[:-w].copy()
            yield f"votes{threshold}_{w}", fast | (counts >= minimum)
    for cap in (3.75, 4.0, 4.25, 4.75, 5.0):
        yield f"fixed{cap}", slow | (x > cap)


def summarize(flags: np.ndarray, pos: np.ndarray, base: np.ndarray) -> dict[str, int | list[int]]:
    before = pos[:, 0] - 1
    hits = starts(flags)[pos]
    any_hit = hits.any(1)
    delay = hits.argmax(1)[any_hit] + 1
    tail = flags[pos[:, [-1]] + np.arange(1, 257)]
    return {
        "n": len(pos),
        "hits": int(any_hit.sum()),
        "prior": int(flags[before].sum()),
        "lost": int((base & ~any_hit).sum()),
        "gain": int((any_hit & ~base).sum()),
        "suffix": int(tail.sum()),
        "first16": int(hits[:, :16].any(1).sum()),
        "active": int(flags[pos].sum()),
        "latencies": np.bincount(delay, minlength=pos.shape[1] + 1).tolist(),
    }


def replay(job: tuple) -> list:
    path, key, cut, hours = job
    with np.load(path) as a:
        p, n, c = [a[f"{key}_{k}"] for k in "pnc"]
    ref = c, settings(c)
    bg = {name: int(starts(flags).sum()) for name, flags in paths(n, cut, ref)}
    rows = []
    for width in (8, 16, 32, 128):
        x, pos = splice(n, p, width)
        policies = dict(paths(x, cut, ref))
        if not np.array_equal(policies["paired3"], policies["votes3.5_2"]):
            raise ValueError("Paired streaming mismatch")
        base = starts(policies["fast"])[pos].any(1)
        for name, flags in policies.items():
            rows.append(
                {
                    "site": key,
                    "policy": name,
                    "width": width,
                    "background": bg[name],
                    "hours": hours,
                    "flows": len(n),
                    **summarize(flags, pos, base),
                }
            )
    return rows


def main() -> None:
    jobs = {}
    for r in json.loads((OUT / "continuous.json").read_text())["rows"]:
        if r["mode"] == "comp_crossfit_hgb" and r["policy"] == "restart_aware":
            key = f"{r['mode']}_{r['arp_file']}_{r['benign_file']}"
            jobs[key] = (ROOT / "diad_hgb_scores.npz", key, r["threshold"], r["background_hours"])
    for r in json.loads((OUT / "confirmation.json").read_text())["ciciomt_2024_arp"]["continuous"]:
        if r["mode"] == "crossfit_adapted" and r["policy"] == "restart_aware":
            jobs[r["mode"]] = (OUT / "iomt_scores.npz", r["mode"], r["threshold"], None)
    with ProcessPoolExecutor(4) as pool:
        rows = [r for group in pool.map(replay, jobs.values()) for r in group]
    (OUT / "long_replay.json").write_text(
        json.dumps(rows, allow_nan=False, separators=(",", ":")) + "\n"
    )


if __name__ == "__main__":
    main()
