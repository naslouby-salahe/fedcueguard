"""DIAD subgroup and port ablation. Buckets enter only after predictions are made."""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from docs.validation.context import provider
from docs.validation.robust import Trial, join, predict, scores, training
from docs.validation.shift import POINT, verify

from fedcueguard.datasets.external.loader import _load_cache
from fedcueguard.experiment.studies.extensions.external import build_loso_site
from fedcueguard.learning.calibration import calibration_threshold, run_maxima
from fedcueguard.types import ExternalDataset, ItemCount, Panels, TrafficBucket

DATASET = "cic_iot_diad_2024"


def breakdown(values: np.ndarray, panel: Panels, labels: np.ndarray, count: int) -> dict:
    n = len(labels)
    peaks = run_maxima(values, panel.lengths)
    cut = calibration_threshold(peaks[n : n + count], POINT)
    if cut is None:
        raise ValueError("Insufficient calibration support")
    lens = panel.lengths[:n]
    hits = values[: lens.sum()] > cut
    cov = np.add.reduceat(hits.astype(float), lens.cumsum() - lens) / lens
    benign = labels == TrafficBucket.BENIGN.value
    return {
        "coverage": float(cov[~benign].mean()),
        "fpr": float((cov[benign] > 0).mean()),
        "families": {
            str(key): float(cov[labels == key].mean()) for key in np.unique(labels[~benign])
        },
    }


def run(trial: Trial) -> list[dict]:
    cohort = _load_cache(Path(f"outputs/cache/{DATASET}.npz"), ExternalDataset(DATASET))
    if tuple(cohort.columns[:2]) != ("Src Port", "Dst Port"):
        raise ValueError("Unexpected port columns")
    rec = build_loso_site(cohort, ItemCount(trial.site))
    peers = [
        provider(s, i + 100 * trial.repeat, trial.schedule)
        for i, s in enumerate(cohort.sites)
        if i != trial.site
    ]
    cal = rec.cal_panel
    count = len(cal.lengths) // 2
    split = cal.lengths[:count].sum()
    data = [training(s, "all") for s in peers]
    data.append((cal.windows[:split], np.zeros(split, bool), np.ones(split)))
    panel = join([rec.test_panel, Panels(cal.windows[split:], cal.lengths[count:])])
    rows = []
    for offset in (0, 2):
        train = [(x[:, offset:], y, w) for x, y, w in data]
        test = Panels(panel.windows[:, offset:], panel.lengths)
        pred = predict(train, test, 41 + trial.site + 100 * trial.repeat)
        values = scores(pred, panel.lengths)["damped"]
        labels = np.array([b.value for b in cohort.sites[trial.site].buckets])
        benign = labels == TrafficBucket.BENIGN.value
        labels = labels[~benign | (benign.cumsum() > len(cal.lengths))]
        if not np.array_equal(labels == TrafficBucket.BENIGN.value, rec.test_ben):
            raise ValueError("Unexpected episode order")
        report = breakdown(values, panel, labels, len(cal.lengths) - count)
        rows.append({**vars(trial), "ports": not offset, **report})
    return rows


if __name__ == "__main__":
    marker = verify(DATASET)
    jobs = [
        Trial(DATASET, s, r, i) for r in range(5) for s in ("early", "spread") for i in range(4)
    ]
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows = [row for block in pool.map(run, jobs) for row in block]
    Path("outputs/families.json").write_text(
        json.dumps({"cache": marker, "rows": rows}, indent=2, allow_nan=False) + "\n"
    )
