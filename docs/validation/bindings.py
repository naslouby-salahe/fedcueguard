"""Cross-check flow labels with packet binding conflicts and UNSW device counters."""

import csv
import hashlib
import itertools
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from fedcueguard.learning.calibration import calibration_threshold
from fedcueguard.types import OperatingPoint

ROOT = Path("data/shared")
LIMIT = 65536
CONFLICT_LIMIT = 2
MINUTES = 1440
BLOCK = 10
WIDTH = 60
MARGIN = 120


def conflicts(events: list[tuple[tuple[str, str], ...]]) -> np.ndarray:
    owners = defaultdict(set)
    changed = set()
    result = []
    for pairs in events:
        for ip, mac in pairs:
            if (
                ip.startswith("192.168.")
                and not ip.endswith(".255")
                and mac not in ("", "ff:ff:ff:ff:ff:ff", "00:00:00:00:00:00", "none")
            ):
                owners[ip].add(mac)
                if len(owners[ip]) > 1:
                    changed.add(ip)
        result.append(len(changed))
    return np.array(result)


def packet(path: Path) -> dict:
    with path.open() as f:
        reader = csv.reader(f)
        header = next(reader)
        if header[1:5] != ["src_mac", "dst_mac", "src_ip", "dst_ip"]:
            raise ValueError(path.name)
        rows = [tuple(zip(v[3:5], v[1:3], strict=True)) for v in itertools.islice(reader, LIMIT)]
    if len(rows) != LIMIT:
        raise ValueError("Short recording")
    trace = conflicts(rows)
    first = np.flatnonzero(trace >= CONFLICT_LIMIT)
    return {
        "file": path.name,
        "attack": "ArpSpoofing" in path.name,
        "packets": len(trace),
        "conflicts": int(trace[-1]),
        "first_alarm": int(first[0] + 1) if len(first) else None,
        "fraction_after_alarm": float((trace >= CONFLICT_LIMIT).mean()),
        "blocks": {
            str(size): float(
                np.mean(
                    [
                        conflicts(rows[i : i + size])[-1] >= CONFLICT_LIMIT
                        for i in range(0, LIMIT, size)
                    ]
                )
            )
            for size in (1024, 4096, 16384)
        },
    }


def minutes(path: Path) -> tuple:
    with path.open() as f:
        reader = csv.reader(f)
        header = next(reader)
        indices = [
            header.index(f"{direction}LocalArpPortAllPacket") for direction in ("From", "To")
        ]
        data = np.array(
            [[float(v[0]) / 1000, float(v[indices[0]]), float(v[indices[1]])] for v in reader]
        )
    if np.any(np.diff(data[:, 0]) <= 0):
        raise ValueError("Unexpected time order")
    return data[:, 0], data[:, 1], data[:, 2]


def device(path: Path) -> list[dict]:
    annotations = (
        path.parents[2] / "annotations" / "annotations" / (path.name.split("_")[0] + ".csv")
    )
    with annotations.open() as f:
        attacks = [(float(v[0]), float(v[1]), v[-1].strip()) for v in csv.reader(f)]
    t, incoming, outgoing = minutes(path)
    if t[MINUTES] + MARGIN >= min(start for start, _, _ in attacks):
        raise ValueError("Calibration overlaps attack")
    background = np.arange(len(t)) >= MINUTES
    segments = []
    for start, end, label in attacks:
        background &= (t < start - MARGIN) | (t > end + MARGIN)
        if label.startswith("ArpSpoof"):
            interior = (t >= start + WIDTH) & (t < end - WIDTH)
            if not interior.any():
                raise ValueError("No attack interior")
            segments.append((label, interior, (t >= start) & (t < end)))
    starts = np.arange(MINUTES, len(t) - BLOCK + 1, BLOCK)
    blocks = starts[:, None] + np.arange(BLOCK)
    blocks = blocks[
        background[blocks].all(1) & ((t[blocks[:, -1]] - t[blocks[:, 0]]) < WIDTH * BLOCK)
    ]
    rows = []
    for mode, score in (("volume", incoming), ("imbalance", incoming - outgoing)):
        peaks = score[:MINUTES].reshape(-1, BLOCK).max(1)
        threshold = calibration_threshold(peaks, OperatingPoint.POPULATION_TAIL)
        if threshold is None or not len(blocks):
            raise ValueError("Missing support")
        for floor in (0, 10, 30):
            cut = max(floor, threshold)
            hits = score > cut
            rows.append(
                {
                    "device": hashlib.sha256(path.name.encode()).hexdigest()[:10],
                    "method": mode,
                    "floor": floor,
                    "threshold": cut,
                    "negative_blocks": len(blocks),
                    "fpr": float(hits[blocks].any(1).mean()),
                    "attacks": [
                        {
                            "label": label,
                            "minutes": int(mask.sum()),
                            "coverage": float(hits[mask].mean()),
                            "full_coverage": float(hits[full].mean()),
                            "hit": bool(hits[mask].any()),
                        }
                        for label, mask, full in segments
                    ],
                }
            )
    return rows


if __name__ == "__main__":
    base = next((ROOT / "CIC_IoT_DIAD_2024").glob("Device*"))
    captures = sorted(
        [*(base / "BenignTraffic").glob("*.csv"), *base.glob("Spoofing/MITM-ArpSpoofing/*.csv")]
    )
    devices = sorted((ROOT / "UNSW-IoT-Attack-Flows").glob("flowdata/flowdata/*_flowstats.csv"))
    result = {
        "packet": [packet(f) for f in captures],
        "device": [r for f in devices for r in device(f)],
    }
    Path("outputs/bindings.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
