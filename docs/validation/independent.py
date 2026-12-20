"""Independent network controls using only local numeric flow summaries."""

import hashlib
import json
from pathlib import Path

import numpy as np
from docs.validation.feng_compact import panel

from fedcueguard.experiment.adaptive.prefix_training import histogram_model, source_probability
from fedcueguard.experiment.compact import panel_layout, support_bytes
from fedcueguard.learning.adaptive_ferns import masses_from_groups
from fedcueguard.learning.calibration import calibration_threshold
from fedcueguard.learning.residual import guarded_masses
from fedcueguard.protocol.detector import detector_scores, encode_detector
from fedcueguard.types import ItemCount, OperatingPoint, Repetition, Seed, Switch

ROOT = Path("../datp-shared-data/raw")
REF = 120
BLOCK = 16
COLUMNS = (0, 1, 2, 12, 13, 14, 30, 31, 32, 80, 81, 82)


def read(path: Path) -> np.ndarray:
    x = np.loadtxt(path, delimiter=",", skiprows=1, usecols=COLUMNS, ndmin=2)
    if not np.isfinite(x).all():
        raise ValueError("Invalid input")
    z = np.sign(x) * np.log1p(np.abs(x))
    return z[: len(z) // BLOCK * BLOCK].reshape(-1, BLOCK, len(COLUMNS)).mean(1)


def transform(x: np.ndarray, ref: np.ndarray, view: str) -> np.ndarray:
    q1, center, q3 = np.percentile(ref, [25, 50, 75], axis=0)
    z = (x - center) / np.maximum(0.1, q3 - q1)
    if view == "tail":
        return np.abs(z) - 3
    if view == "range":
        return np.abs(z) - np.maximum(1, np.abs((ref - center) / np.maximum(0.1, q3 - q1)).max(0))
    return np.column_stack([z + 1, z - 1, np.abs(z) - 3])


def site(benign: np.ndarray, source: np.ndarray, target: dict, view: str = "signed") -> dict:
    if len(benign) <= 2 * REF:
        raise ValueError("Missing benign support")
    ref = benign[:REF]
    normal = benign[REF:]
    x = transform(np.vstack([normal, source]), ref, view)
    return {
        "train": panel(x),
        "labels": np.r_[np.zeros(len(normal)), np.ones(len(source))],
        "cal": transform(normal[:REF], ref, view),
        "benign": transform(normal[REF:], ref, view),
        "test": {k: transform(v, ref, view) for k, v in target.items()},
    }


def evaluate(sites: dict, name: str, excluded: tuple = ()) -> list:
    train = [v for k, v in sites.items() if k != name and k not in excluded]
    test = sites[name]
    panels = [v["train"] for v in train]
    pairs = [
        (v["labels"], source_probability(v["train"], v["labels"], Seed(41), ItemCount(j)))
        for j, v in enumerate(train)
    ]
    plain = [masses_from_groups(g) for g, _ in pairs]
    layout = panel_layout(panels, panels[0], Seed(41), Repetition(5))
    rows = []
    for method, masses in (("plain", plain), ("guarded", guarded_masses(pairs))):
        model = histogram_model(layout, masses, Switch(1))
        cut = calibration_threshold(
            detector_scores(model.detector, test["cal"]), OperatingPoint.POPULATION_TAIL
        )
        if cut is None:
            raise ValueError("Unsupported")
        hits = {k: detector_scores(model.detector, x) > cut for k, x in test["test"].items()}
        alerts = detector_scores(model.detector, test["benign"]) > cut
        rows.append(
            {
                "recipient": name,
                "method": method,
                "cut": float(cut),
                "release": len(encode_detector(model.detector)),
                "wire": model.upload
                + support_bytes(panels)
                + (2 * len(train) if method == "guarded" else 0),
                "benign": len(alerts),
                "fpr": float(alerts.mean()),
                "positive": sum(map(len, hits.values())),
                "hit": float(np.concatenate(list(hits.values())).mean()),
                "by_capture": {k: [int(v.sum()), len(v)] for k, v in hits.items()},
            }
        )
    return rows


def count_control(test: dict) -> dict:
    scores = np.sum(test["cal"] > 0, axis=1).astype(float)
    cut = calibration_threshold(scores, OperatingPoint.POPULATION_TAIL)
    if cut is None:
        raise ValueError("Insufficient support")
    hits = np.concatenate([np.sum(x > 0, axis=1) > cut for x in test["test"].values()])
    return {
        "cut": float(cut),
        "hit": float(hits.mean()),
        "fpr": float((np.sum(test["benign"] > 0, axis=1) > cut).mean()),
    }


def checks(sites: dict) -> list:
    rows = []
    for k, v in sites.items():
        if not v["test"]:
            continue
        siblings = tuple(n for n in sites if n != k and n.split("_")[0] == k.split("_")[0])
        rows.append(
            {
                "recipient": k,
                "count": count_control(v),
                "excluded": siblings,
                "vendor": evaluate(sites, k, siblings) if siblings else [],
            }
        )
    return rows


def botnet() -> dict:
    raw = {}
    digests = {}
    root = ROOT / "N-BaIoT"
    for folder in sorted(p for p in root.iterdir() if p.is_dir()):
        files = [
            folder / "benign_traffic.csv",
            *sorted(folder.glob("gafgyt_attacks/*.csv")),
            *sorted(folder.glob("mirai_attacks/*.csv")),
        ]
        for path in files:
            with path.open("rb") as stream:
                digests[str(path.relative_to(root))] = hashlib.file_digest(
                    stream, "sha256"
                ).hexdigest()
        benign = read(files[0])
        attacks = np.vstack([read(f) for f in files if f.parent.name == "gafgyt_attacks"])
        targets = {f.stem: read(f) for f in files if f.parent.name == "mirai_attacks"}
        raw[folder.name] = benign, attacks, targets
    if len(set(digests.values())) != len(digests):
        raise ValueError("Repeated capture")
    rows = []
    for view in ("signed", "tail", "range"):
        sites = {k: site(*data, view) for k, data in raw.items()}
        for k, v in sites.items():
            if v["test"]:
                rows.extend({"view": view, **r} for r in evaluate(sites, k))
    return {"sha256": digests, "rows": rows, "range_checks": checks(sites)}


if __name__ == "__main__":
    Path("outputs/independent.json").write_text(
        json.dumps(botnet(), allow_nan=False, indent=2) + chr(10)
    )
