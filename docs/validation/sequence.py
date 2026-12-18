"""Score within-episode traffic changes and pooled host/traffic supervision."""

import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
from docs.validation.context import provider
from docs.validation.families import breakdown
from docs.validation.robust import (
    DATA,
    Trial,
    evaluate,
    join,
    log_features,
    predict,
    scores,
    training,
)
from docs.validation.shift import verify

from fedcueguard.datasets.external.loader import _load_cache
from fedcueguard.experiment.studies.extensions.external import build_loso_site
from fedcueguard.types import ExternalDataset, ItemCount, Panels, TrafficBucket


def changes(panel: Panels) -> Panels:
    x = panel.windows
    delta = np.abs(np.diff(log_features(x), axis=0, prepend=log_features(x[:1])))
    delta[panel.lengths.cumsum() - panel.lengths] = 0
    return Panels(np.column_stack((x, delta)), panel.lengths)


def targets(data: dict) -> dict:
    if "host" not in data:
        return data
    h, t, s = data["host"], data["traffic"], data["shuffled"]
    return {
        "traffic": t,
        "host": h,
        "both": h & t,
        "either": h | t,
        "placebo_both": s & t,
        "placebo_either": s | t,
    }


def run(trial: Trial) -> list[dict]:
    cohort = _load_cache(Path(f"outputs/cache/{trial.dataset}.npz"), ExternalDataset(trial.dataset))
    rec = build_loso_site(cohort, ItemCount(trial.site))
    peers = []
    for i, site in enumerate(cohort.sites):
        if i != trial.site:
            p = provider(site, i + 100 * trial.repeat, trial.schedule)
            peers.append(replace(p, panel=changes(p.panel), target=targets(p.target)))
    cal = rec.cal_panel
    count = len(cal.lengths) // 2
    split = cal.lengths[:count].sum()
    held = Panels(cal.windows[split:], cal.lengths[count:])
    extra = changes(Panels(cal.windows[:split], cal.lengths[:count])).windows
    panel = changes(join([rec.test_panel, held, *(s.check for s in peers)]))
    rows = []
    for target in peers[0].target:
        data = [training(s, target) for s in peers]
        data.append((extra, np.zeros(split, bool), np.ones(split)))
        pred = predict(data, panel, 41 + trial.site + 100 * trial.repeat)
        values = scores(pred, panel.lengths)["damped"]
        report = evaluate(values, panel.lengths, rec.test_ben, len(held.lengths))
        labels = np.array([b.value for b in cohort.sites[trial.site].buckets])
        benign = labels == TrafficBucket.BENIGN.value
        labels = labels[~benign | (benign.cumsum() > len(cal.lengths))]
        families = breakdown(values, panel, labels, len(held.lengths))["families"]
        rows.append({**vars(trial), "target": target, "families": families, "metrics": report})
    print(trial, flush=True)
    return rows


if __name__ == "__main__":
    markers = {name: verify(name) for name in DATA}
    jobs = [
        Trial(d, s, r, i)
        for d in reversed(DATA)
        for r in range(5)
        for s in ("early", "spread")
        for i in range(4)
    ]
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = [row for block in pool.map(run, jobs) for row in block]
    Path("outputs/sequence.json").write_text(
        json.dumps({"cache": markers, "rows": rows}, indent=2, allow_nan=False) + "\n"
    )
