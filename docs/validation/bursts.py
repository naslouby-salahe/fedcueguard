"""Extract service direction, diversity and timing without retaining endpoint identifiers."""

import csv
import json
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from docs.validation.crowdsensing import FILES, OMIT, ROOT, verified

BURST = 0.01
SERVICE = 1024


def packet(row: list) -> tuple:
    t = float(row[0])
    return t, int(row[6]), row[2], row[4], row[3], row[5]


def buckets(f: dict) -> dict:
    out = defaultdict(list)
    with verified(f).open(encoding="utf-8-sig") as handle:
        rows = csv.reader(handle)
        if "Protocol" not in next(rows):
            return {}
        for row in rows:
            try:
                v = packet(row)
            except (ValueError, IndexError):
                continue
            a = out[int(v[0]) // 5]
            if row[3] not in OMIT and row[5] not in OMIT:
                a.append(v)
    return out


def describe(rows: list[tuple[float, int, str, str, str, str]]) -> list[float]:
    if not rows:
        return [0] * 17
    t, size, src, dst, sport, dport = zip(*sorted(rows), strict=True)
    gap = np.diff(t)
    bins = np.bincount(((np.asarray(t) % 30) * 10).astype(int))
    splits = np.flatnonzero(gap > BURST) + 1
    return [
        len(rows),
        len(set(src)),
        len(set(dst)),
        len(set(sport)),
        len(set(dport)),
        len(set(size)),
        np.mean(size),
        np.std(size),
        sum(p.isdigit() and int(p) < SERVICE for p in sport),
        sum(p.isdigit() and int(p) < SERVICE for p in dport),
        bins.max(),
        np.count_nonzero(bins),
        len(splits),
        max(np.diff(np.r_[0, splits, len(t)])),
        *(np.quantile(gap, [0.1, 0.5, 0.9]) if len(gap) else [0] * 3),
    ]


def extract(job: tuple) -> tuple:
    (device, c), files = job
    parts = {}
    for f in files:
        for k, v in buckets(f).items():
            parts.setdefault(k, v)
    with np.load(ROOT / f"site_filtered_{device}_{c}.npz") as a:
        rich = np.array(
            [describe([v for j in range(6) for v in parts.get(6 * t + j, [])]) for t in a["t"]]
        )
        if not np.array_equal(rich[:, 0], a["x"][:, :, 0].sum(1)):
            raise ValueError("Packet count mismatch")
    np.save(ROOT / f"burst_{device}_{c}.npy", rich)
    return device, c


def main() -> None:
    groups = defaultdict(list)
    for f in json.loads(FILES.read_text()):
        device, c = f["path"].split("/")[4:6]
        groups[int(device[-1]), int(c[0])].append(f)
    with ProcessPoolExecutor(4) as pool:
        for key in pool.map(extract, sorted(groups.items())):
            print(key, flush=True)


if __name__ == "__main__":
    main()
