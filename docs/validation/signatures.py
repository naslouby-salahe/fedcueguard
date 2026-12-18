"""Additive source histograms for DIAD. Score each recipient with integer tables."""

import json
from pathlib import Path

import numpy as np
from docs.validation.context import prefix
from docs.validation.robust import join
from docs.validation.shift import verify
from docs.validation.specialist import NAME
from docs.validation.transfer_stress import report

from fedcueguard.datasets.external.loader import _load_cache
from fedcueguard.experiment.studies.extensions.external import build_loso_site
from fedcueguard.types import ExternalDataset, ExternalSite, ItemCount

FIELDS = (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 12, 13, 36, 37, 45, 46, 47, 48, 49, 67, 68, 69, 70)
PAIRS = (
    (0, 1),
    (1, 67),
    (1, 68),
    (1, 6),
    (1, 7),
    (1, 5),
    (67, 68),
    (6, 7),
    (4, 5),
    (8, 12),
    (9, 13),
    (0, 67),
)
SIZE = 1024


def codes(x: np.ndarray, seed: int) -> np.ndarray:
    a = np.abs(x).astype(np.uint64)
    rng = np.random.default_rng(seed)
    cols = [a[:, i] for i in FIELDS] + [a[:, i] * 65537 + a[:, j] for i, j in PAIRS]
    mult = rng.integers(1, 2**63, size=len(cols), dtype=np.uint64) * 2 + 1
    return ((np.column_stack(cols) * mult) >> 54).astype(int) + SIZE * np.arange(len(cols))


def counts(site: ExternalSite, seed: int) -> np.ndarray:
    x = codes(site.panels.windows, seed)
    y = np.repeat([k.value for k in site.buckets], site.panels.lengths)
    return np.stack(
        [
            np.bincount(x[mask].ravel(), minlength=x.shape[1] * SIZE)
            for mask in (y == "benign", y == "arp", y != "benign")
        ]
    )


def weights(h: np.ndarray) -> np.ndarray:
    neg = h[0]
    ratios = (h[1:] + 1) / (neg + 1)
    return np.clip(np.log(ratios * h[0].sum() / h[1:].sum(1)[:, None]), -4, 4)


def signals(w: np.ndarray, ids: np.ndarray) -> dict:
    out = {}
    for name, ix in (
        ("all", slice(None)),
        ("pairs", slice(len(FIELDS), None)),
        ("single", slice(0, len(FIELDS))),
    ):
        arp, attack = w[:, ids[:, ix]].mean(2)
        out[name] = arp
        out[name + "_joint"] = np.maximum(arp, attack)
    return out


def running(x: np.ndarray, lens: np.ndarray, k: int) -> np.ndarray:

    t = np.arange(1, len(x) + 1) - np.repeat(lens.cumsum() - lens, lens)
    return prefix(x, lens) * t / (t + k)


def study() -> list[dict]:
    c = _load_cache(Path(f"outputs/cache/{NAME}.npz"), ExternalDataset(NAME))
    rows = []
    for repeat in range(5):
        seed = 127 + repeat
        h = [counts(s, seed) for s in c.sites]
        for j, site in enumerate(c.sites):
            rec = build_loso_site(c, ItemCount(j))
            panel = join([rec.test_panel, rec.cal_panel])
            labels = np.array([k.value for k in site.buckets])
            b = labels == "benign"
            labels = labels[~b | (b.cumsum() > len(rec.cal_panel.lengths))]
            if not np.array_equal(labels == "benign", rec.test_ben):
                raise ValueError("Test order")
            w = weights(sum(v for i, v in enumerate(h) if i != j))
            ids = codes(panel.windows, seed)
            for name, z in signals(w, ids).items():
                for k in (1, 4, 10):
                    score = running(z, panel.lengths, k)
                    rows.extend(
                        dict(
                            site=j,
                            repeat=repeat,
                            model=name,
                            method=str(k),
                            margin=margin,
                            **report(score, panel.lengths, labels, margin),
                        )
                        for margin in (0.0, 0.02, 0.05)
                    )
    return rows


if __name__ == "__main__":
    Path("outputs/signatures.json").write_text(
        json.dumps({"cache": verify(NAME), "rows": study()}, indent=2, allow_nan=False) + "\n"
    )
