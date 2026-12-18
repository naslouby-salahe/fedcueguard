"""Fixed DIAD consensus on later rows and recording-disjoint ARP challenges."""

import csv
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from docs.validation.consensus import aggregate
from docs.validation.contrast import fit
from docs.validation.shift import verify
from docs.validation.specialist import NAME
from docs.validation.transfer_stress import report

from fedcueguard.datasets.external.cohorts.diad import _numeric_positions
from fedcueguard.datasets.external.cohorts.episodes import parse_token
from fedcueguard.datasets.external.loader import _load_cache
from fedcueguard.datasets.external.parsing import sanitize_episode
from fedcueguard.experiment.studies.extensions.external import build_loso_site
from fedcueguard.types import ExternalDataset, ItemCount

WIDTH = 16
TAIL = 2560
HEAD = 6400
BENIGN = 4032


def read(path: Path, columns: tuple[str, ...]) -> np.ndarray:
    with path.open() as f:
        reader = csv.reader(f)
        header = next(reader)
        pos = _numeric_positions(header)
        if tuple(header[i] for i in pos) != columns:
            raise ValueError("Feature mismatch")
        data = [row for row in reader if len(row) == len(header)]
    if len(data) < HEAD + TAIL:
        raise ValueError("Overlap")
    selected = data[:HEAD] + data[-TAIL:]
    return sanitize_episode([[parse_token(row[i]) for i in pos] for row in selected])


def panel(j: int) -> tuple:
    c = _load_cache(Path(f"outputs/cache/{NAME}.npz"), ExternalDataset(NAME))
    root = next(Path("data/shared/CIC_IoT_DIAD_2024").glob("Anomaly*"))
    benign = [read(f, c.columns) for f in sorted(root.glob("Benign/*.csv"))]
    attack = [read(f, c.columns) for f in sorted(root.glob("Spoofing/ARP*/*.csv"))]
    if (len(benign), len(attack)) != (4, 2):
        raise ValueError("Unexpected DIAD recordings")
    if j < len(c.sites):
        peers = [s for i, s in enumerate(c.sites) if i != j]
        x = np.vstack([s.panels.windows for s in peers])
        y = np.concatenate(
            [np.repeat([k.value for k in s.buckets], s.panels.lengths) for s in peers]
        )
        cal = build_loso_site(c, ItemCount(j)).cal_panel.windows
        test = [np.split(a[-TAIL:], 4)[j] for a in attack + benign]
        keys = ["arp"] * len(attack) + ["benign"] * len(benign)
    else:
        index = j - len(c.sites)
        other = []
        for site in c.sites:
            labels = np.repeat([k.value for k in site.buckets], site.panels.lengths)
            other.append(site.panels.windows[~np.isin(labels, ["arp", "benign"])])
        x = np.vstack(
            [attack[1 - index][:HEAD], *(v[:BENIGN] for v in benign[1 - index :: 2]), *other]
        )
        y = np.array(["arp"] * HEAD + ["benign"] * (2 * BENIGN) + ["other"] * sum(map(len, other)))
        held = benign[index::2]
        cal = np.vstack([v[:BENIGN] for v in held])
        test = [attack[index][-TAIL:], *(v[-TAIL:] for v in held)]
        keys = ["arp", "benign", "benign"]
    return x, y, np.vstack([*test, cal]), np.repeat(keys, len(test[0]) // WIDTH)


def run(j: int) -> dict:
    x, y, test, labels = panel(j)
    lens = np.full(len(test) // WIDTH, WIDTH)
    scores = np.stack([fit(x, y, test, 1117 + 100 * r + j) for r in range(5)])
    arp, broad = aggregate(scores, lens, "capped", 12)
    stats = report(np.maximum(arp, broad - 0.25), lens, labels, 0.05)
    print(j, flush=True)
    return {
        "site": j,
        "attack_episodes": int((labels == "arp").sum()),
        "benign_episodes": int((labels == "benign").sum()),
        **stats,
    }


if __name__ == "__main__":
    marker = verify(NAME)
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(run, range(6)))
    Path("outputs/checkpoint.json").write_text(
        json.dumps({"cache": marker, "rows": rows}, indent=2, allow_nan=False) + "\n"
    )
