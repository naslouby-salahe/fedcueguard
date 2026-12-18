"""DIAD supervised ARP specialist and all-attack ensemble. Offline upper bound."""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from docs.validation.context import prefix
from docs.validation.robust import join
from docs.validation.shift import verify
from docs.validation.transfer_stress import report

from fedcueguard.datasets.external.loader import _load_cache
from fedcueguard.experiment.studies.extensions.external import build_loso_site
from fedcueguard.types import ExternalDataset, ItemCount, Panels, TrafficBucket

NAME = "cic_iot_diad_2024"


def learn(train: np.ndarray, labels: np.ndarray, test: np.ndarray, seed: int) -> dict:
    from sklearn.ensemble import HistGradientBoostingClassifier

    out = {}
    attack = labels != TrafficBucket.BENIGN.value
    for name, positive in (("specialist", labels == TrafficBucket.ARP.value), ("general", attack)):
        keep = positive | ~attack
        idx = np.flatnonzero(keep)
        rng = np.random.default_rng(seed)
        selected = rng.choice(idx, size=int(0.6 * len(idx)), replace=False)
        model = HistGradientBoostingClassifier(
            max_iter=120,
            max_leaf_nodes=23,
            learning_rate=0.12,
            l2_regularization=1,
            class_weight="balanced",
            random_state=seed,
            early_stopping=False,
        )
        model.fit(train[selected], positive[selected])
        out[name] = model.decision_function(test)
    out["average"] = (out["general"] + out["specialist"]) / 2
    out["union"] = np.maximum(out["general"], out["specialist"])
    return out


def variants(logits: np.ndarray, lens: np.ndarray) -> dict[str, np.ndarray]:
    step = np.arange(1, len(logits) + 1) - np.repeat(lens.cumsum() - lens, lens)
    damp = step / (step + 1)
    return {
        "positive": prefix(np.logaddexp(0, logits), lens) * damp,
        "signed": prefix(logits, lens) * damp,
        "bounded": prefix(np.clip(logits, -4, 4), lens) * damp,
    }


def run(job: tuple[int, int, bool]) -> list[dict]:
    j, r, ensemble = job
    cohort = _load_cache(Path(f"outputs/cache/{NAME}.npz"), ExternalDataset(NAME))
    rec = build_loso_site(cohort, ItemCount(j))
    cal = rec.cal_panel
    if ensemble:
        ids = np.arange(len(cal.lengths))
        order = np.r_[ids[1::2], ids[::2]]
        offsets = np.r_[0, cal.lengths.cumsum()]
        cal = Panels(
            np.vstack([cal.windows[offsets[i] : offsets[i + 1]] for i in order]), cal.lengths[order]
        )
    mid = len(cal.lengths) // 2
    split = cal.lengths[:mid].sum()
    test = join([rec.test_panel, Panels(cal.windows[split:], cal.lengths[mid:])])
    peers = [s for i, s in enumerate(cohort.sites) if i != j]
    train = np.vstack([*(s.panels.windows for s in peers), cal.windows[:split]])
    labels = np.concatenate(
        [
            *(np.repeat([k.value for k in s.buckets], s.panels.lengths) for s in peers),
            np.repeat(TrafficBucket.BENIGN.value, split),
        ]
    )
    fits = [
        learn(train, labels, test.windows, 41 + j + 100 * r + 10000 * b)
        for b in (range(1, 6) if ensemble else range(1))
    ]
    models = {k: np.mean([fit[k] for fit in fits], axis=0) for k in fits[0]}
    keys = np.array([k.value for k in cohort.sites[j].buckets])
    benign = keys == TrafficBucket.BENIGN.value
    keys = keys[~benign | (benign.cumsum() > len(cal.lengths))]
    if not np.array_equal(keys == TrafficBucket.BENIGN.value, rec.test_ben):
        raise ValueError("Unexpected ordering")
    rows = []
    for model, logits in models.items():
        for method, z in variants(logits, test.lengths).items():
            rows.extend(
                {
                    "site": j,
                    "repeat": r,
                    "model": model,
                    "method": method,
                    "margin": margin,
                    **report(z, test.lengths, keys, margin),
                }
                for margin in (0.0, 0.25, 0.5)
            )
    evidence = [
        variants(models[model], test.lengths)["positive"] for model in ("general", "specialist")
    ]
    size = len(rec.test_panel.windows)
    broad, arp = [z - z[size:].max() for z in evidence]
    for penalty in (0.25, 0.50, 0.75):
        joint = np.maximum(broad - penalty, arp)
        rows.extend(
            {
                "site": j,
                "repeat": r,
                "model": f"dual_{penalty}",
                "method": "positive",
                "margin": margin,
                **report(joint, test.lengths, keys, margin),
            }
            for margin in (0.25, 0.30, 0.35)
        )
    print(job, flush=True)
    return rows


if __name__ == "__main__":
    ensemble = "--ensemble" in sys.argv
    marker = verify(NAME)
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = [
            row
            for block in pool.map(
                run, [(j, r, ensemble) for r in range(5 if ensemble else 10) for j in range(4)]
            )
            for row in block
        ]
    Path("outputs/ensemble.json" if ensemble else "outputs/specialist.json").write_text(
        json.dumps({"cache": marker, "rows": rows}, indent=2, allow_nan=False) + "\n"
    )
