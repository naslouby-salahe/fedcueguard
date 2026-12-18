"""Combine five source-only models. Compare signed and positive prefix accumulation."""

import json
from pathlib import Path

import numpy as np
from docs.validation.robust import join
from docs.validation.shift import verify
from docs.validation.signatures import running
from docs.validation.specialist import NAME
from docs.validation.transfer_stress import report

from fedcueguard.datasets.external.loader import _load_cache
from fedcueguard.experiment.studies.extensions.external import build_loso_site
from fedcueguard.types import ExternalDataset, ItemCount


def aggregate(scores: np.ndarray, lens: np.ndarray, mode: str, k: int) -> np.ndarray:
    v = np.mean(scores, axis=0)
    if mode == "positive":
        v = np.logaddexp(0, v)
    if mode == "capped":
        v = np.clip(v, -2, 4)
    return np.stack([running(z, lens, k) for z in v])


def study() -> list[dict]:
    c = _load_cache(Path(f"outputs/cache/{NAME}.npz"), ExternalDataset(NAME))
    rows = []
    for j, site in enumerate(c.sites):
        rec = build_loso_site(c, ItemCount(j))
        panel = join([rec.test_panel, rec.cal_panel])
        labels = np.array([k.value for k in site.buckets])
        b = labels == "benign"
        labels = labels[~b | (b.cumsum() > len(rec.cal_panel.lengths))]
        if not np.array_equal(labels == "benign", rec.test_ben):
            raise ValueError("Test order")
        scores = np.stack([np.load(Path("outputs") / f"contrast_{j}_{r}.npy") for r in range(5)])
        for mode in ("signed", "capped", "positive"):
            for k in (3, 6, 12, 24):
                arp, broad = aggregate(scores, panel.lengths, mode, k)
                for penalty in (0.25, 0.5, 0.75, 1.0):
                    joint = np.maximum(broad - penalty, arp)
                    rows.extend(
                        {
                            "site": j,
                            "model": mode,
                            "method": f"k{k}_penalty{penalty}",
                            "margin": margin,
                            **report(joint, panel.lengths, labels, margin),
                        }
                        for margin in (0.0, 0.05, 0.1, 0.15, 0.2)
                    )
    return rows


if __name__ == "__main__":
    Path("outputs/consensus.json").write_text(
        json.dumps({"cache": verify(NAME), "rows": study()}, indent=2, allow_nan=False) + "\n"
    )
