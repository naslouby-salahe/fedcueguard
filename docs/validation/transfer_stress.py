"""Leave one site out with and without source attack annotations."""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from docs.validation.context import reference_indices
from docs.validation.robust import join, predict, scores
from docs.validation.shift import POINT, verify

from fedcueguard.datasets.external.loader import _load_cache
from fedcueguard.experiment.studies.extensions.external import build_loso_site
from fedcueguard.learning.calibration import calibration_threshold, run_maxima
from fedcueguard.types import ExternalDataset, ExternalSite, ItemCount, Panels, TrafficBucket

DATA = ("gotham_2025", "cic_iot_diad_2024")


def samples(source: ExternalSite, mode: str, seed: int) -> tuple:
    known = reference_indices(source, "early")
    label = np.array([k.value for k in source.buckets])
    positive = label != TrafficBucket.BENIGN.value
    keep = np.ones(len(positive), bool)
    if mode == "weak":
        positive = ~np.isin(np.arange(len(positive)), known)
    if mode == "sparse":
        rng = np.random.default_rng(seed)
        keep[:] = False
        keep[known] = True
        for k in np.unique(label[positive]):
            ids = np.flatnonzero(label == k)
            keep[rng.choice(ids, min(16, len(ids)), replace=False)] = True
    use = np.repeat(keep, source.panels.lengths)
    return (
        source.panels.windows[use],
        np.repeat(positive, source.panels.lengths)[use],
        np.ones(use.sum()),
    )


def report(
    v: np.ndarray, lens: np.ndarray, labels: np.ndarray, margin: float = 0
) -> dict[str, float | dict[str, float]]:
    n = len(labels)
    peaks = run_maxima(v, lens)
    cut = calibration_threshold(peaks[n:], POINT)
    if cut is None:
        raise ValueError("Insufficient support")
    cut += margin
    length = lens[:n]
    frac = (
        np.add.reduceat((v[: length.sum()] > cut).astype(float), length.cumsum() - length) / length
    )
    benign = labels == TrafficBucket.BENIGN.value
    return {
        "coverage": float(frac[~benign].mean()),
        "fpr": float((frac[benign] > 0).mean()),
        "families": {str(k): float(frac[labels == k].mean()) for k in np.unique(labels[~benign])},
    }


def fit(data: list[tuple], panel: Panels, seed: int) -> dict:
    from sklearn.ensemble import HistGradientBoostingClassifier

    p = predict(data, panel, seed)
    x, y, _ = (np.concatenate(col) for col in zip(*data, strict=True))
    rng = np.random.default_rng(seed)
    idx = np.concatenate(
        [
            rng.choice(ix, min(len(ix), 7000), replace=False)
            for ix in (np.flatnonzero(y), np.flatnonzero(~y))
        ]
    )
    model = HistGradientBoostingClassifier(
        max_iter=60,
        max_leaf_nodes=15,
        learning_rate=0.15,
        l2_regularization=1,
        class_weight="balanced",
        random_state=seed,
        early_stopping=False,
    )
    model.fit(x[idx], y[idx])
    q = model.predict_proba(panel.windows)[:, 1]
    return {"trees": p, "boost": q, "blend": (p + q) / 2}


def run(job: tuple[str, int, int]) -> list[dict]:
    name, j, r = job
    cohort = _load_cache(Path(f"outputs/cache/{name}.npz"), ExternalDataset(name))
    rec = build_loso_site(cohort, ItemCount(j))
    cal = rec.cal_panel
    split = cal.lengths[: len(cal.lengths) // 2].sum()
    held = Panels(cal.windows[split:], cal.lengths[len(cal.lengths) // 2 :])
    panel = join([rec.test_panel, held])
    labels = np.array([k.value for k in cohort.sites[j].buckets])
    benign = labels == TrafficBucket.BENIGN.value
    labels = labels[~benign | (benign.cumsum() > len(cal.lengths))]
    if not np.array_equal(labels == TrafficBucket.BENIGN.value, rec.test_ben):
        raise ValueError("Unexpected order")
    rows = []
    for target in ("weak", "sparse", "full"):
        seed = 41 + j + 100 * r
        data = [
            samples(site, target, seed + idx) for idx, site in enumerate(cohort.sites) if idx != j
        ]
        data.append((cal.windows[:split], np.zeros(split, bool), np.ones(split)))
        for model, prob in fit(data, panel, seed).items():
            for method, val in scores(prob, panel.lengths).items():
                if method == "damped":
                    for pad in (0.1, 0.25):
                        alt = report(val, panel.lengths, labels, pad)
                        rows.append(
                            {
                                "dataset": name,
                                "site": j,
                                "repeat": r,
                                "target": target,
                                "model": model,
                                "method": f"margin_{pad}",
                                **alt,
                            }
                        )
                result = report(val, panel.lengths, labels)
                rows.append(
                    {
                        "dataset": name,
                        "site": j,
                        "repeat": r,
                        "target": target,
                        "model": model,
                        "method": method,
                        **result,
                    }
                )
    print(job, flush=True)
    return rows


if __name__ == "__main__":
    cache = {name: verify(name) for name in DATA}
    jobs = [(name, j, r) for r in range(5) for name in DATA for j in range(4)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = [row for block in pool.map(run, jobs) for row in block]
    Path("outputs/transfer_stress.json").write_text(
        json.dumps({"cache": cache, "rows": rows}, indent=2, allow_nan=False) + "\n"
    )
