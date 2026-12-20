"""Endpoint ablation on rich Feng packets with host and traffic proxy controls."""

import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from docs.validation.crowdsensing import arrays, deviation
from docs.validation.feng_shift import DEVICES, evaluate, inputs, variants

from fedcueguard.core.moments import fixed_point_moment
from fedcueguard.core.partition import gap_cut, traffic_groups
from fedcueguard.experiment.adaptive.prefix_training import histogram_model, source_probability
from fedcueguard.experiment.compact import panel_layout
from fedcueguard.learning.adaptive_ferns import EpisodeMasses
from fedcueguard.learning.residual import residual_masses
from fedcueguard.protocol.detector import detector_scores
from fedcueguard.types import ItemCount, Panels, Repetition, Seed, Switch


def panel(z: np.ndarray) -> Panels:
    return Panels(z, np.ones(len(z), dtype=np.int64))


def site(d: int, n: int, view: str) -> dict:
    data = inputs(d)
    z = variants(data, n)[view]
    cols = [0, 2, 4, 6, 13, 15]
    z = z[
        :,
        cols
        + ([k + data[0].shape[1] for k in cols] if view != "scaled" else [1, 5, 7, 10, 12, 16]),
    ]
    _, h, y, _, _ = arrays(d)
    use = np.isfinite(h).all(1) & (np.arange(len(y)) >= n)
    host = deviation(h[use], h[:n][np.isfinite(h[:n]).all(1)])
    bits = np.column_stack([host > cut for cut in (0.5, 1, 2, 4, 8)]).astype(np.int64)
    cue = np.abs(z[use]).mean(1)
    x = np.column_stack([z + 1, z - 0.25, z - 1])
    return {
        "cue": cue,
        "host": bits,
        "moment": fixed_point_moment(cue, bits.astype(float)),
        "x": x,
        "y": y,
        "train": panel(x[use]),
        "label": (y[use] > 1).astype(float),
    }


def masses(train: list) -> dict:
    arms = defaultdict(list)
    for j, v in enumerate(train):
        other = max((s for s in train if s is not v), key=lambda s: len(s["cue"]))
        peer = gap_cut(v["host"] @ other["moment"])
        traffic = traffic_groups(v["cue"])
        if not np.ptp(peer) or np.dot(peer - peer.mean(), v["cue"]) <= 0:
            peer = traffic
        for name, g in (("peer", peer), ("traffic", traffic), ("label", v["label"])):
            p = source_probability(v["train"], g, Seed(41), ItemCount(j))
            arms[name].append(EpisodeMasses(g, 1 - g))
            arms[name + "_residual"].append(residual_masses(g, p))
    return arms


def main() -> None:
    rows = []
    for view in ("scaled", "context4", "context16"):
        n = 120
        sites = {d: site(d, n, view) for d in DEVICES}
        for d, test in sites.items():
            train = [v for k, v in sites.items() if k != d]
            layout = panel_layout(
                [v["train"] for v in train], panel(test["x"]), Seed(41), Repetition(5)
            )
            for name, arm in masses(train).items():
                fit = histogram_model(layout, arm, Switch(1))
                score = detector_scores(fit.detector, test["x"])
                rows.append(
                    {"method": name, "view": view, "device": d, **evaluate(score, test["y"], n)}
                )
            print(view, d, flush=True)
    Path("outputs/feng_compact.json").write_text(json.dumps(rows, allow_nan=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
