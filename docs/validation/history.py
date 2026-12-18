"""Test running traffic statistics and soft supervision in compact detectors."""

import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
from docs.validation.context import (
    Provider,
    compact,
    compact_scores,
    novelty,
    provider,
    reference_indices,
    summarize,
)
from docs.validation.shift import DATA, evaluate, verify

from fedcueguard.datasets.external.loader import _load_cache
from fedcueguard.experiment.studies.extensions.external import build_loso_site
from fedcueguard.types import ExternalDataset, ItemCount, Panels


def running(panel: Panels) -> Panels:
    x = panel.windows
    y = np.sign(x) * np.log1p(abs(x))
    out = np.empty((len(x), 2 * x.shape[1]))
    start = 0
    for size in panel.lengths:
        chunk = y[start : start + size]
        scale = np.arange(1, size + 1)[:, None]
        avg = chunk.cumsum(axis=0) / scale
        var = (chunk * chunk).cumsum(axis=0) / scale - avg * avg
        out[start : start + size] = np.column_stack((avg, np.maximum(var, 0)))
        start += size
    return Panels(out, panel.lengths)


def weights(source: Provider, hosts: np.ndarray, seed: int) -> dict:
    from scipy.stats import rankdata

    known = source.negative
    traffic = summarize(source.panel)
    scaled = traffic / (traffic[known].std(axis=0) + 0.1)
    h = rankdata(novelty(hosts, known)) / int((~known).sum())
    t = rankdata(novelty(scaled, known)) / len(h)
    random = np.random.default_rng(seed)
    groups = {}
    for name, weight in (
        ("host_soft", h),
        ("traffic_soft", t),
        ("shuffle_soft", random.permutation(h)),
        ("joint", h * t),
    ):
        value = np.zeros(len(known))
        value[~known] = weight**2
        groups[name] = value
    return groups


def run(job: tuple[str, str, int]) -> list[dict]:
    name, schedule, r = job
    cohort = _load_cache(Path(f"outputs/cache/{name}.npz"), ExternalDataset(name))
    sources = []
    for i, site in enumerate(cohort.sites):
        p = provider(site, i + 100 * r, schedule)
        if site.hosts is not None:
            ids = reference_indices(site, schedule)
            h = np.delete(site.hosts, ids[::4], axis=0)
            p.target.update(weights(p, h, i + 100 * r))
        sources.append(replace(p, panel=running(p.panel), check=running(p.check)))
    rows = []
    for j in range(len(sources)):
        rec = build_loso_site(cohort, ItemCount(j))
        peers = [s for i, s in enumerate(sources) if i != j]
        parts = [running(rec.test_panel), running(rec.cal_panel), *(s.check for s in peers)]
        panel = Panels(
            np.vstack([p.windows for p in parts]), np.concatenate([p.lengths for p in parts])
        )
        for target in peers[0].target:
            payload = compact(peers, target, 41 + j, r)
            scores = compact_scores(payload, panel)
            metrics = evaluate(scores, panel.lengths, rec.test_ben, len(rec.cal_panel.lengths))
            rows.append(
                {
                    "dataset": name,
                    "target": target,
                    "schedule": schedule,
                    "site": j,
                    "repeat": r,
                    "bytes": len(payload),
                    "method": "running",
                    "metrics": metrics,
                }
            )
    print(job, flush=True)
    return rows


if __name__ == "__main__":
    markers = {name: verify(name) for name in DATA}
    jobs = [(name, s, r) for r in range(5) for name in DATA for s in ("early", "spread")]
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = [row for block in pool.map(run, jobs) for row in block]
    Path("outputs/history.json").write_text(
        json.dumps({"cache": markers, "rows": rows}, indent=2, allow_nan=False) + "\n"
    )
