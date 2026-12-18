"""Measure the incremental value of noisy host targets under identical upload noise."""

import json
import sys
from pathlib import Path

import numpy as np
from docs.validation.context import prefix
from docs.validation.noisy import direction, distance, local, moments

from fedcueguard.config import study_config
from fedcueguard.core.moments import PerturbationSpec, gaussian_sigma
from fedcueguard.core.partition import traffic_groups
from fedcueguard.datasets.programs import load_programs, verify_development_data
from fedcueguard.datasets.splits import reproduce_splits
from fedcueguard.experiment.compact import CompactContext, LayoutData, layout_data, rotation_context
from fedcueguard.experiment.screen import screen_senders
from fedcueguard.experiment.support import measure, passed_senders, rotation_support
from fedcueguard.learning.ferns import quantize, score_windows
from fedcueguard.types import L2Sensitivity, Metric, OperatingPoint, Repetition, Switch

BASE_SEED = 2411


def assess(ctx: CompactContext, data: LayoutData, w: np.ndarray, dist: np.ndarray) -> dict:
    lengths = np.r_[ctx.held.lengths, ctx.held.calibration]
    z = score_windows(data.scored, quantize(w).values())
    k = np.arange(1, len(z) + 1) - np.repeat(lengths.cumsum() - lengths, lengths)
    mixed = prefix(dist + np.tanh(z / max(np.std(w), 1e-9)), lengths) * k / (k + 3)
    out = {}
    # Equivalent to increasing the benign cutoff by 0.1 in the distance scale.
    guarded = mixed.copy()
    guarded[: ctx.held.lengths.sum()] -= 0.1
    for method, v in (("raw", z), ("fusion", mixed), ("guarded", guarded)):
        t = measure(ctx.held, v)[0][OperatingPoint.POPULATION_TAIL]
        out[method] = {"coverage": t[Metric.COVERAGE], "fpr": t[Metric.FALSE_ALERTS]}
    return out


def inputs(ctx: CompactContext, spec: PerturbationSpec, rng: np.random.Generator) -> dict:
    host = moments(ctx, spec)
    traffic = [traffic_groups(v.cue) for v in ctx.sites.views]
    shuffled = [rng.permutation(g) for g in host]
    joint = [(h + t) / 2 for h, t in zip(host, traffic, strict=True)]
    return {"host": host, "traffic": traffic, "shuffled": shuffled, "joint": joint}


def study(seed: int) -> list[dict]:
    verify_development_data()
    p = load_programs()
    s = reproduce_splits(p)
    screen = screen_senders(p, s)
    rules = study_config()
    rows = []
    for i, m in enumerate(s.manifests):
        if not rotation_support(p, m).supported:
            continue
        ctx = rotation_context(p, m, frozenset(passed_senders(screen, m.rotation)))
        data = layout_data(ctx, Repetition(rules.compact.first_layout))
        _, ref = local(p, m, data)
        dist = distance(ctx.held.windows, ref)
        for eps in rules.perturbations.epsilons:
            spec = PerturbationSpec(eps, rules.perturbations.delta, Switch(0))
            scale = gaussian_sigma(L2Sensitivity(2.0), eps, spec.delta)
            for repeat in range(5):
                rng = np.random.default_rng([seed, i, repeat])
                noise = rng.normal(0, scale, data.coverage[0].cells)
                for name, g in inputs(ctx, spec, rng).items():
                    metrics = assess(ctx, data, direction(data, g) + noise, dist)
                    if seed == BASE_SEED:
                        metrics.pop("guarded")
                    rows.append(
                        {
                            "recipient": m.rotation.recipient,
                            "seed": m.rotation.seed,
                            "repeat": repeat,
                            "epsilon": eps,
                            "target": name,
                            "metrics": metrics,
                        }
                    )
    return rows


if __name__ == "__main__":
    extra = "--replicate" in sys.argv
    Path("outputs/replicate.json" if extra else "outputs/privileged.json").write_text(
        json.dumps(study(9831 if extra else BASE_SEED), indent=2, allow_nan=False) + "\n"
    )
