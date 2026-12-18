"""DIAD. Rotate recipient negatives, retain only out-of-fold calibration scores."""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from docs.validation.robust import join
from docs.validation.shift import verify
from docs.validation.specialist import NAME, learn, variants
from docs.validation.transfer_stress import report

from fedcueguard.datasets.external.loader import _load_cache
from fedcueguard.experiment.studies.extensions.external import build_loso_site
from fedcueguard.types import ExternalDataset, ItemCount, TrafficBucket


def run(job: tuple[int, int]) -> list[dict]:
    j, r = job
    cohort = _load_cache(Path(f"outputs/cache/{NAME}.npz"), ExternalDataset(NAME))
    rec = build_loso_site(cohort, ItemCount(j))
    cal = rec.cal_panel
    panel = join([rec.test_panel, cal])
    peers = [s for i, s in enumerate(cohort.sites) if i != j]
    x = np.vstack([s.panels.windows for s in peers])
    y = np.concatenate([np.repeat([k.value for k in s.buckets], s.panels.lengths) for s in peers])
    keys = np.array([k.value for k in cohort.sites[j].buckets])
    benign = keys == TrafficBucket.BENIGN.value
    keys = keys[~benign | (benign.cumsum() > len(cal.lengths))]
    if not np.array_equal(keys == TrafficBucket.BENIGN.value, rec.test_ben):
        raise ValueError("Unexpected ordering")
    n = len(rec.test_panel.windows)
    seed = 90001 + j + 100 * r
    folds = np.random.default_rng(seed).permutation(len(cal.lengths)) % 4
    values = []
    for fold in range(4):
        train = np.repeat(folds != fold, cal.lengths)
        models = learn(
            np.vstack([x, cal.windows[train]]),
            np.r_[y, np.repeat(TrafficBucket.BENIGN.value, train.sum())],
            panel.windows,
            seed + fold * 10,
        )
        scores = np.stack([models["general"], models["specialist"]])
        scores[:, n:][:, train] = np.nan
        values.append(scores)
    logits = np.nanmean(values, axis=0)
    broad, arp = [variants(z, panel.lengths)["positive"] for z in logits]
    rows = []
    for penalty in (0.0, 0.25, 0.5):
        joint = np.maximum(broad - penalty, arp)
        rows.extend(
            {
                "site": j,
                "repeat": r,
                "model": f"dual_{penalty}",
                "margin": margin,
                "method": "positive",
                **report(joint, panel.lengths, keys, margin),
            }
            for margin in (0.0, 0.1, 0.2, 0.3)
        )
    print(job, flush=True)
    return rows


if __name__ == "__main__":
    marker = verify(NAME)
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = [
            row
            for block in pool.map(run, [(j, r) for r in range(5) for j in range(4)])
            for row in block
        ]
    Path("outputs/crossfit.json").write_text(
        json.dumps({"cache": marker, "rows": rows}, indent=2, allow_nan=False) + "\n"
    )
