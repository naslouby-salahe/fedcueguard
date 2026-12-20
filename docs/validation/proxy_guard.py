"""Replicated random and cue-clustered proxy corruption."""

import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from docs.validation.residual_host import score_record, site_targets
from docs.validation.weight_study import weighted

from fedcueguard.datasets.programs import load_programs, verify_development_data
from fedcueguard.datasets.splits import SplitManifest, reproduce_splits
from fedcueguard.experiment.adaptive.prefix_training import histogram_model, source_probability
from fedcueguard.experiment.compact import CompactContext, layout_data, rotation_context
from fedcueguard.experiment.screen import screen_senders
from fedcueguard.experiment.support import passed_senders, rotation_support
from fedcueguard.learning.adaptive_ferns import EpisodeMasses
from fedcueguard.protocol.detector import detector_scores, encode_detector
from fedcueguard.types import ItemCount, Repetition, Switch

LIMIT = 0.05
RARE = 0.2


def gate(g: np.ndarray, p: np.ndarray) -> EpisodeMasses:
    if np.mean(np.square(g - p)) > LIMIT or np.mean(g) < RARE:
        return EpisodeMasses(g, 1 - g)
    return weighted(g, p, 0.1, 2)[0]


def perturb(ctx: CompactContext, m: SplitManifest, i: int, repeat: int) -> dict:
    arms = defaultdict(list)
    for j, (t, panel) in enumerate(zip(site_targets(ctx, 1701 + i), ctx.sites.panels, strict=True)):
        original = t.groups["donor"]
        rng = np.random.default_rng([8001, repeat, i, j])
        shuffle = rng.random(len(original))
        for rate in (0, 0.05, 0.10, 0.20):
            for mode in ("iid", "cluster"):
                if not rate and (repeat or mode == "cluster"):
                    continue
                mask = shuffle < rate
                if mode == "cluster":
                    mask = np.zeros(len(original), bool)
                    order = np.argsort(ctx.sites.views[j].cue, kind="stable")
                    mask[
                        np.roll(order, int(shuffle[0] * len(order)))[: round(rate * len(order))]
                    ] = True
                g = np.where(mask, 1 - original, original)
                prob = (
                    source_probability(panel, g, m.rotation.seed, ItemCount(j))
                    if rate
                    else t.probs["donor"]
                )
                cap = np.minimum(0.1 + np.square(g - prob), 0.25)
                for name, mass in (
                    ("guard", gate(g, prob)),
                    ("plain", EpisodeMasses(g, 1 - g)),
                    ("residual", weighted(g, prob, 0.1, 2)[0]),
                    ("cap", EpisodeMasses(g * cap, (1 - g) * cap)),
                ):
                    arms[mode, rate, name].append(mass)
    return arms


def main() -> None:
    verify_development_data()
    programs = load_programs()
    splits = reproduce_splits(programs)
    screen = screen_senders(programs, splits)
    rows = []
    for i, m in enumerate(splits.manifests):
        if not rotation_support(programs, m).supported:
            continue
        ctx = rotation_context(programs, m, frozenset(passed_senders(screen, m.rotation)))
        data = layout_data(ctx, Repetition(5))
        for repeat in range(3):
            for (mode, rate, name), masses in perturb(ctx, m, i, repeat).items():
                fit = histogram_model(data, masses, Switch(1))
                row = score_record(
                    ctx,
                    detector_scores(fit.detector, ctx.held.windows),
                    {},
                    [bytes(encode_detector(fit.detector))],
                )
                rows.append(
                    {
                        "recipient": str(m.rotation.recipient),
                        "seed": int(m.rotation.seed),
                        "repeat": repeat,
                        "noise": rate,
                        "mode": mode,
                        "method": name,
                        "coverage": row["coverage"],
                        "fpr": row["fpr"],
                        "detector_sha256": row["detector_sha256"],
                    }
                )
    Path("outputs/proxy_guard.json").write_text(json.dumps(rows, allow_nan=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
