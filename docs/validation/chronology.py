"""Recording-disjoint DIAD ARP evaluation in timestamp order, with local benign calibration."""

import csv
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from docs.validation.signatures import running
from docs.validation.transfer_stress import report

from fedcueguard.datasets.external.cohorts.diad import _numeric_positions
from fedcueguard.datasets.external.parsing import sanitize_episode

ROOT = Path("outputs/chronology")
LIMIT = 20000


def prepare(job: tuple[int, Path]) -> dict:
    i, path = job
    labels = Counter()
    times = []
    rows = []
    with path.open() as f:
        reader = csv.reader(f)
        header = next(reader)
        pos = _numeric_positions(header)
        for row in reader:
            labels[row[header.index("Label")]] += 1
            times.append(
                datetime.strptime(row[header.index("Timestamp")], "%d/%m/%Y %I:%M:%S %p")
                .replace(tzinfo=UTC)
                .timestamp()
            )
            rows.append([float(row[k]) for k in pos])
    order = np.argsort(times, kind="stable")
    np.save(ROOT / f"{i}.npy", sanitize_episode(rows)[order])
    return {
        "file": path.name,
        "count": len(rows),
        "backsteps": int((np.diff(times) < 0).sum()),
        "labels": dict(labels),
    }


def episodes(x: np.ndarray, width: int) -> np.ndarray:
    return x[: len(x) // width * width]


def evaluate(scores: tuple, width: int, mode: str) -> dict:
    pos, neg, cal = [episodes(x, width) for x in scores]
    labels = np.repeat(["arp", "benign"], [len(pos) // width, len(neg) // width])
    z = np.concatenate((pos, neg, cal))
    lens = np.full(len(z) // width, width)
    if mode == "capped":
        z = np.clip(z, -2, 4)
    result = report(running(z, lens, 12), lens, labels, 0.05)
    return {
        "width": width,
        "method": mode,
        "attack": len(pos) // width,
        "benign": len(neg) // width,
        "cal": len(cal) // width,
        **result,
    }


def run(job: tuple[int, int]) -> list[dict]:
    from sklearn.ensemble import HistGradientBoostingClassifier

    i, j = job
    data = [np.load(ROOT / f"{idx}.npy", mmap_mode="r") for idx in range(6)]
    rng = np.random.default_rng(8501 + 10 * i + j)

    def sample(x: np.ndarray) -> np.ndarray:
        return x[rng.choice(len(x), min(LIMIT, len(x)), replace=False)]

    pos = sample(data[1 - i])
    neg = np.vstack([sample(data[k]) for k in range(2, 6) if k != j])
    x = np.vstack([pos, neg])
    y = np.arange(len(x)) < len(pos)
    cut = len(data[j]) // 4
    test = np.vstack([data[i], data[j][cut:], data[j][:cut]])
    pred = []
    for seed in range(3):
        m = HistGradientBoostingClassifier(
            max_iter=160,
            max_leaf_nodes=31,
            learning_rate=0.1,
            l2_regularization=1,
            class_weight="balanced",
            early_stopping=False,
            random_state=seed,
            max_features=0.75,
        )
        m.fit(x, y)
        pred.append(m.decision_function(test))
    scores = tuple(np.split(np.mean(pred, axis=0), [len(data[i]), len(test) - cut]))
    print(job, flush=True)
    return [
        {"arp_file": i, "benign_file": j, **evaluate(scores, w, mode)}
        for w in (16, 64, 128)
        for mode in ("signed", "capped")
    ]


if __name__ == "__main__":
    ROOT.mkdir(exist_ok=True)
    root = next(Path("data/shared/CIC_IoT_DIAD_2024").glob("Anomaly*"))
    paths = sorted(root.glob("Spoofing/ARP*/*.csv")) + sorted(root.glob("Benign/*.csv"))
    with ProcessPoolExecutor(max_workers=3) as pool:
        files = list(pool.map(prepare, enumerate(paths)))
        rows = [
            row
            for block in pool.map(run, [(i, j) for i in range(2) for j in range(2, 6)])
            for row in block
        ]
    Path("outputs/chronology.json").write_text(
        json.dumps({"files": files, "rows": rows}, indent=2, allow_nan=False) + "\n"
    )
