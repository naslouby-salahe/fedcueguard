"""Out-of-domain Android application and industrial flow controls."""

import csv
import hashlib
import json
import re
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from docs.validation.feng_compact import panel
from docs.validation.independent import REF, ROOT, evaluate, site, transform

from fedcueguard.core.moments import fixed_point_moment
from fedcueguard.core.partition import gap_cut, traffic_groups

MINIMUM = 1000
LIMIT = 2000
SOURCES = 3
NETWORK = (8, 9, 10, 12, 20, 21, 22, 23, 25, 26, 29, 31)
HOST = (33, 35, 37, 39, 41, 43, 45, 47, 49, 51, 53, 55)


def android() -> dict:
    root = ROOT / "CIC-InvesAndMal2019"
    ids = set()
    hashes = set()
    groups = defaultdict(list)
    skip = defaultdict(int)
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*.csv")):
        category = path.relative_to(root).parts[0]
        token = path.name.split(".pcap")[0]
        key = token.split("-")[-1]
        if not re.fullmatch(
            r"[a-zA-Z0-9_]+(?:[.][a-zA-Z0-9_]+)+" if category == "beningn" else "[a-fA-F0-9]{32}",
            key,
        ):
            skip["unidentified"] += 1
            continue
        if key in ids:
            skip["repeat"] += 1
            continue
        x = np.loadtxt(path, delimiter=",", skiprows=1, usecols=range(7, 19), ndmin=2)
        if not len(x) or not np.isfinite(x).all():
            skip["empty"] += 1
            continue
        z = np.log1p(np.abs(x)).mean(0)
        if z.tobytes() in hashes:
            skip["duplicate"] += 1
            continue
        ids.add(key)
        hashes.add(z.tobytes())
        digest.update(z.tobytes())
        groups[category].append(z)
    normal = np.random.default_rng(41).permutation(np.array(groups.pop("beningn")))
    sites = {}
    for k, benign in zip(sorted(groups), np.array_split(normal, len(groups)), strict=True):
        attacks = np.array(groups[k])
        sites[k] = site(benign, attacks, {k: attacks})
    return {
        "skipped": dict(skip),
        "features": digest.hexdigest(),
        "rows": [r for k in sites for r in evaluate(sites, k)],
    }


def industrial_data() -> tuple:
    path = next((ROOT / "X-IIoTID").glob("*.csv"))
    days = defaultdict(list)
    invalid = defaultdict(int)
    with path.open() as stream:
        reader = csv.reader(stream)
        next(reader)
        for row in reader:
            if "/" not in row[0] or row[-1] not in ("Normal", "Attack"):
                invalid["metadata"] += 1
                continue
            try:
                data = [float(row[i]) for i in (1, *NETWORK)]
            except ValueError:
                invalid["network"] += 1
                continue
            try:
                host = [float(row[i]) for i in HOST]
            except ValueError:
                invalid["retained_without_host"] += 1
                host = [np.nan] * len(HOST)
            days[row[0]].append([*data, *host, float(row[-1] == "Attack")])
    return days, invalid


def day_site(values: list, view: str, *, training: bool) -> dict | None:
    rows = np.array(values)
    if training:
        rows = rows[np.isfinite(rows).all(1)]
    rows = rows[np.isfinite(rows[:, : 1 + len(NETWORK)]).all(1)]
    rows = rows[np.argsort(rows[:, 0], kind="stable")]
    negative = rows[:, -1] == 0
    if min(negative.sum(), (~negative).sum()) < MINIMUM:
        return None
    x = np.sign(rows[:, 1:-1]) * np.log1p(np.abs(rows[:, 1:-1]))
    start = np.flatnonzero(negative)[2 * REF - 1]
    test = rows[:, 0] > rows[start, 0]
    if not (test & ~negative).any() or not (test & negative).any():
        return None
    normal = x[negative]
    net = x[:, : len(NETWORK)]
    attacks = net[test & ~negative]
    ref = normal[:REF, : len(NETWORK)]
    data = site(
        np.vstack([normal[: 2 * REF, : len(NETWORK)], net[test & negative]]),
        attacks,
        {"attack": attacks},
        view,
    )
    if not training:
        return data
    used = np.random.default_rng(41).permutation(np.flatnonzero(test))[:LIMIT]
    data["train"] = panel(transform(net[used], ref, view))
    data["labels"] = rows[used, -1]
    bits = (transform(x[used, len(NETWORK) :], normal[:REF, len(NETWORK) :], "tail") > 0).astype(
        np.int64
    )
    cue = np.maximum(data["train"].windows, 0).mean(1)
    data.update(bits=bits, cue=cue, moment=fixed_point_moment(cue, bits.astype(float)))
    return data


def industrial(view: str = "range") -> dict:
    days, invalid = industrial_data()
    sites = {}
    for key in sorted(days, key=lambda k: datetime.strptime(k, "%d/%m/%Y").replace(tzinfo=UTC)):
        data = day_site(days[key], view, training=len(sites) < SOURCES)
        if data is not None:
            sites[key] = data
    train = dict(list(sites.items())[:SOURCES])
    result = []
    for rule in ("label", "traffic", "peer"):
        sources = {}
        for k, v in train.items():
            peer = next(w for n, w in train.items() if k != n)
            g = gap_cut(v["bits"] @ peer["moment"])
            traffic = traffic_groups(v["cue"])
            if not np.ptp(g) or np.dot(g - g.mean(), v["cue"]) <= 0:
                g = traffic
            sources[k] = {
                **v,
                "labels": {"label": v["labels"], "traffic": traffic, "peer": g}[rule],
            }
        for k, v in sites.items():
            if k not in sources:
                result.extend({"rule": rule, **r} for r in evaluate({**sources, k: v}, k))
    return {"source_dates": list(train), "invalid": invalid, "days": len(days), "rows": result}


if __name__ == "__main__":
    for name, study in (
        ("android", android),
        ("industrial", industrial),
        ("industrial_signed", lambda: industrial("signed")),
    ):
        Path(f"outputs/{name}.json").write_text(
            json.dumps(study(), allow_nan=False, indent=2) + chr(10)
        )
