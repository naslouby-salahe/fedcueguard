"""Source-only DIAD classifiers and likelihood accumulation."""

import json
from concurrent.futures import ProcessPoolExecutor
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


def fit(x: np.ndarray, y: np.ndarray, test: np.ndarray, seed: int) -> np.ndarray:
    from sklearn.ensemble import HistGradientBoostingClassifier

    scores = []
    for attack in [y == "arp", y != "benign"]:
        keep = attack | (y == "benign")
        model = HistGradientBoostingClassifier(
            max_iter=160,
            max_leaf_nodes=31,
            learning_rate=0.1,
            l2_regularization=1,
            class_weight="balanced",
            random_state=seed,
            early_stopping=False,
            max_features=0.75,
        )
        model.fit(x[keep], attack[keep])
        scores.append(model.decision_function(test))
    return np.stack(scores)


def run(job: tuple[int, int]) -> list[dict]:
    j, r = job
    c = _load_cache(Path(f"outputs/cache/{NAME}.npz"), ExternalDataset(NAME))
    rec = build_loso_site(c, ItemCount(j))
    panel = join([rec.test_panel, rec.cal_panel])
    peers = [s for i, s in enumerate(c.sites) if i != j]
    x = np.vstack([s.panels.windows for s in peers])
    y = np.concatenate([np.repeat([k.value for k in s.buckets], s.panels.lengths) for s in peers])
    labels = np.array([k.value for k in c.sites[j].buckets])
    b = labels == "benign"
    labels = labels[~b | (b.cumsum() > len(rec.cal_panel.lengths))]
    if not np.array_equal(labels == "benign", rec.test_ben):
        raise ValueError("Test order")
    scores = fit(x, y, panel.windows, 1117 + 100 * r + j)
    np.save(Path("outputs") / f"contrast_{j}_{r}.npy", scores)
    rows = []
    for name, v in [
        ("positive", np.logaddexp(0, scores)),
        ("odds", scores),
        ("trimmed", np.clip(scores, -2, 6)),
    ]:
        for k in (1, 4, 12):
            arp, broad = [running(z, panel.lengths, k) for z in v]
            for penalty in (0.0, 1.0, 3.0):
                joint = np.maximum(broad - penalty, arp)
                rows.extend(
                    {
                        "site": j,
                        "repeat": r,
                        "model": name,
                        "method": f"k{k}_penalty{penalty}",
                        "margin": margin,
                        **report(joint, panel.lengths, labels, margin),
                    }
                    for margin in (0.0, 0.1, 0.2, 0.4)
                )
    print(job, flush=True)
    return rows


if __name__ == "__main__":
    marker = verify(NAME)
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = [
            v
            for block in pool.map(run, [(i, r) for r in range(5) for i in range(4)])
            for v in block
        ]
    Path("outputs/contrast.json").write_text(
        json.dumps({"cache": marker, "rows": rows}, indent=2, allow_nan=False) + "\n"
    )
