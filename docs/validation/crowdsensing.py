"""Device-held-out replication on Feng V2 raw packet and resource logs."""

import csv
import hashlib
import json
import subprocess
import sys
from collections import defaultdict
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from fedcueguard.core.moments import fixed_point_moment
from fedcueguard.core.partition import gap_cut, traffic_groups
from fedcueguard.experiment.adaptive.prefix_training import histogram_model, source_probability
from fedcueguard.experiment.compact import panel_layout
from fedcueguard.learning.adaptive_ferns import EpisodeMasses
from fedcueguard.learning.calibration import calibration_threshold
from fedcueguard.learning.residual import residual_masses
from fedcueguard.protocol.detector import detector_scores
from fedcueguard.types import ItemCount, OperatingPoint, Panels, Repetition, Seed, Switch

ROOT = Path("outputs/research")
FILES = Path(__file__).with_name("feng_files.json")
HOST = [
    "cpu",
    "memory",
    "ioread",
    "iowrite",
    "ioreadbytes",
    "iowritebytes",
    "iobusytime",
    "read_merge",
    "write_merge",
    "sched:sched_process_exec",
    "sched:sched_waking",
    "task:task_newtask",
]
REF = 60


def verified(f: dict) -> Path:
    p = ROOT / "raw" / f["id"]
    if not p.exists() and "--download" in sys.argv:
        p.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(  # noqa: S603
            [  # noqa: S607
                "curl",
                "-fsSL",
                "--retry",
                "4",
                "--retry-delay",
                "20",
                "https://china.scidb.cn/download?fileId=" + f["id"],
                "-o",
                str(p),
            ],
            check=True,
        )
    if (
        p.stat().st_size != f["size"]
        or hashlib.md5(p.read_bytes(), usedforsecurity=False).hexdigest() != f["md5"]
    ):
        raise ValueError(f["path"])
    return p


SMALL_PACKET = 80
LARGE_PACKET = 1000
FILTERED = "--filtered" in sys.argv
TAG = "_filtered" if FILTERED else ""
OMIT = {"22", *(str(i) for i in range(5000, 5011))}


def read_packets(rows: Iterator[list[str]]) -> tuple[dict, int]:
    skipped = 0
    counts = defaultdict(lambda: [0] * 12)
    for row in rows:
        if not row or row[0] == "Time":
            continue
        try:
            t = int(float(row[0])) // 5
            size = int(row[6])
        except (IndexError, ValueError):
            skipped += 1
            continue
        v = counts[t]
        if FILTERED and (row[3] in OMIT or row[5] in OMIT):
            continue
        v[0] += 1
        v[1] += size
        v[2] += row[1] == "TCP"
        v[3] += row[1] == "UDP"
        v[4] += row[1] not in ("TCP", "UDP")
        v[5] += size <= SMALL_PACKET
        v[6] += size >= LARGE_PACKET
        v[7] += row[5] == "443"
        v[8] += row[3] == "443"
        v[9] += row[3] == "53" or row[5] == "53"
        v[10] += row[5] == "80"
        v[11] = max(v[11], size)
    return counts, skipped


def extract(job: tuple) -> tuple:
    (device, condition), files = job
    packets = {}
    hosts = defaultdict(list)
    spans = []
    skipped = 0
    for f in files:
        with verified(f).open(encoding="utf-8-sig") as handle:
            rows = csv.reader(handle)
            header = next(rows)
            if "Protocol" in header:
                counts, errors = read_packets(rows)
                skipped += errors
                if counts:
                    spans.append((min(counts), max(counts)))
                    for t, v in counts.items():
                        packets.setdefault(t, v)
            else:
                cols = [header.index(k) for k in HOST]
                for row in rows:
                    if not row or row[0] == "time":
                        continue
                    try:
                        hosts[int(float(row[0])) // 30].append([float(row[j]) for j in cols])
                    except (IndexError, ValueError):
                        skipped += 1
    epochs = sorted({e for a, b in spans for e in range(a // 6 + 1, b // 6)})
    if not epochs:
        raise ValueError((device, condition, "missing network records"))
    x = np.array([[packets.get(6 * t + j, [0] * 12) for j in range(6)] for t in epochs], float)
    h = np.array(
        [np.mean(hosts[t], 0) if t in hosts else np.full(len(HOST), np.nan) for t in epochs]
    )
    return device, condition, np.array(epochs), x, h, skipped


def cache() -> None:
    groups = defaultdict(list)
    known = {}
    for f in json.loads(FILES.read_text()):
        _, _, _, _, device, condition, *_ = f["path"].split("/")
        if known.setdefault(f["md5"], device) != device:
            raise ValueError("Cross-device duplicate")
        groups[int(device[-1]), int(condition[0])].append(f)
    ROOT.mkdir(exist_ok=True, parents=True)
    with ProcessPoolExecutor(4) as pool:
        for d, c, t, x, h, skipped in pool.map(extract, sorted(groups.items())):
            print(d, c, len(t), int(np.isfinite(h).all(1).sum()), flush=True)
            np.savez(ROOT / f"site{TAG}_{d}_{c}.npz", t=t, x=x, h=h, skipped=skipped)


def deviation(x: np.ndarray, ref: np.ndarray) -> np.ndarray:
    med = np.median(ref, axis=0)
    scale = np.maximum(1, np.percentile(ref, 75, axis=0) - np.percentile(ref, 25, axis=0))
    return np.abs((x - med) / scale)


def panels(x: np.ndarray) -> Panels:
    return Panels(x.reshape(-1, x.shape[-1]), np.full(len(x), 6, dtype=np.int64))


def arrays(d: int) -> tuple:
    parts = []
    for c in range(1, 10):
        with np.load(ROOT / f"site{TAG}_{d}_{c}.npz") as a:
            parts.append((a["t"], a["x"], a["h"], np.full(len(a["t"]), c), int(a["skipped"])))
    t, x, h, y = [np.concatenate([p[i] for p in parts]) for i in range(4)]
    _, inv, n = np.unique(t, return_inverse=True, return_counts=True)
    ok = n[inv] == 1
    x, h, y = x[ok], h[ok], y[ok]
    if len(y) < 2 * REF or not (y[: 2 * REF] == 1).all():
        raise ValueError("Not enough reference and calibration data")
    return x, h, y, ok, parts


def device(d: int) -> dict:
    x, h, y, ok, parts = arrays(d)
    raw = deviation(x[REF:], x[:REF].reshape(-1, x.shape[-1]))
    network = np.concatenate([raw - cut for cut in (0.5, 2, 8)], axis=-1)
    cue = np.log1p(raw).mean((1, 2))
    reference = h[:REF][np.isfinite(h[:REF]).all(1)]
    use = np.isfinite(h[REF:]).all(1)
    host = deviation(h[REF:][use], reference)
    bits = np.column_stack([host > v for v in (0.5, 1, 2, 4, 8)]).astype(np.int64)
    return {
        "panel": panels(network[use]),
        "cue": cue[use],
        "x": network,
        "score": np.log1p(raw).mean(2),
        "host": bits,
        "moment": fixed_point_moment(cue[use], bits.astype(float)),
        "local": np.log1p(host).mean(1),
        "y": y[REF:],
        "labels": (y[REF:][use] > 1).astype(float),
        "audit": {
            "device": d,
            "ambiguous": int((~ok).sum()),
            "unpaired": int((~use).sum()),
            "source": len(host),
            "reference_hosts": len(reference),
            "skipped": sum(p[4] for p in parts),
        },
    }


def result(d: int, name: str, scores: np.ndarray, y: np.ndarray) -> dict:
    z = np.cumsum(scores, 1) / np.arange(1, 7)
    threshold = calibration_threshold(z[:REF].max(1), OperatingPoint.POPULATION_TAIL)
    if threshold is None:
        raise ValueError("Insufficient support")
    alert = z[REF:] > threshold
    label = y[REF:]
    return {
        "device": d,
        "method": name,
        "threshold": float(threshold),
        "benign": int((label == 1).sum()),
        "attacks": int((label > 1).sum()),
        "coverage": float(alert[label > 1].mean()),
        "hit": float(alert[label > 1].any(1).mean()),
        "fpr": float(alert[label == 1].any(1).mean()),
        "family": {str(k): float(alert[label == k].mean()) for k in np.unique(label) if k > 1},
    }


def fit(sites: dict) -> dict:
    rows = []
    decisions = []
    for d, test in sites.items():
        train = [v for j, v in sites.items() if j != d]
        data = panel_layout([v["panel"] for v in train], panels(test["x"]), Seed(41), Repetition(5))
        arms = defaultdict(list)
        for i, v in enumerate(train):
            other = max((a for a in train if a is not v), key=lambda a: len(a["cue"]))
            peer = gap_cut(v["host"] @ other["moment"])
            traffic = traffic_groups(v["cue"])
            fallback = not np.ptp(peer) or np.dot(peer - peer.mean(), v["cue"]) <= 0
            decisions.append(
                {
                    "recipient": d,
                    "source": v["audit"]["device"],
                    "peer": other["audit"]["device"],
                    "fallback": bool(fallback),
                }
            )
            for name, g in [
                ("traffic", traffic),
                ("local", traffic_groups(v["local"])),
                ("peer", traffic if fallback else peer),
                ("supervised", v["labels"]),
            ]:
                prob = source_probability(v["panel"], g, Seed(41), ItemCount(i))
                arms[name].append(EpisodeMasses(g, 1 - g))
                arms[name + "_residual"].append(residual_masses(g, prob))
        for name, masses in arms.items():
            model = histogram_model(data, masses, Switch(1))
            scores = detector_scores(model.detector, panels(test["x"]).windows).reshape(-1, 6)
            rows.append(result(d, name, scores, test["y"]))
        rows.append(result(d, "deviation", test["score"], test["y"]))
    return {"rows": rows, "decisions": decisions, "audit": [v["audit"] for v in sites.values()]}


if __name__ == "__main__":
    if "--reuse" not in sys.argv:
        cache()
    data = fit({i: device(i) for i in range(1, 9)})
    Path(f"outputs/crowdsensing{TAG}.json").write_text(
        json.dumps(data, allow_nan=False, indent=2) + "\n"
    )
