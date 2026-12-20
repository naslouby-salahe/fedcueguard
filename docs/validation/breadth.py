"""Stress complete programs and raw windows without tuning on recipients."""

import json
from pathlib import Path

import numpy as np
from docs.validation.family_transfer import FAMILIES, select
from docs.validation.reliable import balance, separation

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import load_programs, verify_development_data
from fedcueguard.datasets.splits import SplitReport, build_components, reproduce_splits
from fedcueguard.experiment.adaptive.prefix_training import histogram_model, source_probability
from fedcueguard.experiment.compact import CompactContext, _proxies, donor_variant, panel_layout
from fedcueguard.experiment.screen import _screen_all
from fedcueguard.experiment.support import (
    held_out,
    passed_senders,
    rotation_support,
    training_sites,
)
from fedcueguard.learning.adaptive_ferns import EpisodeMasses, masses_from_groups
from fedcueguard.learning.calibration import calibration_threshold, run_maxima
from fedcueguard.learning.residual import guarded_masses, prefix_running_mean, residual_masses
from fedcueguard.protocol.detector import detector_scores, encode_detector
from fedcueguard.types import ItemCount, OperatingPoint, Repetition, Switch

LAYOUTS = (5, 10, 17)
MID = 0.5
FALSE_POSITIVE = 0.1
SINGLE = 0.2
MISS = 0.25
MEDIUM = 0.05
LOW = 0.02


def perturb(groups: list, scenario: str, index: int) -> list:
    result = []
    largest = int(np.argmax([len(g) for g in groups]))
    for j, g in enumerate(groups):
        u = np.random.default_rng([35129, index, j]).random(len(g))
        flips = {
            "clean": u < 0,
            "low": u < LOW,
            "medium": u < MEDIUM,
            "single": (u < SINGLE) & (j == largest),
            "miss": (u < MISS) & (g > MID),
            "false": (u < FALSE_POSITIVE) & (g < MID),
        }[scenario]
        result.append(np.where(flips, 1 - g, g))
    return result


def candidates(ctx: CompactContext, groups: list) -> tuple:
    pairs = [
        (g, source_probability(panel, g, ctx.rotation.seed, ItemCount(j)))
        for j, (g, panel) in enumerate(zip(groups, ctx.sites.panels, strict=True))
    ]
    raw = [residual_masses(g, p) for g, p in pairs]
    plain = [masses_from_groups(g) for g in groups]
    guarded = guarded_masses(pairs)
    gaps = [separation(m, p) if np.ptp(p) else 0.0 for m, (_, p) in zip(raw, pairs, strict=True)]
    accepted = min(gaps) > 0 and sum(v > MID for v in gaps) > len(gaps) / 2
    expected = raw if accepted else plain
    folds = study_config().compact.teacher_folds
    tiny = any(0 < g.sum() <= folds and g.mean() < MID for g in groups)
    if not accepted and tiny and any(g.mean() > MID for g in groups):
        expected = [EpisodeMasses(g * min(1, folds / max(1, g.sum())), 1 - g) for g in groups]
    if any(
        not np.array_equal(m.positive, e.positive) or not np.array_equal(m.negative, e.negative)
        for m, e in zip(guarded, expected, strict=True)
    ):
        raise ValueError("Vote mismatch")
    # Smooth the influence of a dominant site only in the fallback.
    root = [balance(m) for m in plain]
    return (
        {
            "plain": plain,
            "residual": raw,
            "guarded": guarded,
            "root_guard": guarded if accepted else root,
        },
        gaps,
        accepted,
    )


def endpoints(held: object, raw: np.ndarray) -> dict:
    lens = np.r_[held.lengths, held.calibration]
    starts = np.cumsum(lens) - lens
    n = len(held.lengths)
    out = {}
    for name, s in (("prefix", prefix_running_mean(raw, lens, ItemCount(0))), ("window", raw)):
        maxima = run_maxima(s, lens)
        cut = calibration_threshold(maxima[n:], OperatingPoint.POPULATION_TAIL)
        if cut is None:
            raise ValueError("Insufficient calibration")
        hits = np.add.reduceat(s > cut, starts)[:n]
        out[name] = {
            "threshold": float(cut),
            "coverage": float((hits / held.lengths)[~held.benign].mean()),
            "fpr": float((hits[held.benign] > 0).mean()),
            "hit": float((hits[~held.benign] > 0).mean()),
        }
    return out


def evaluate(p: object, m: object, study: tuple) -> list:
    family, index, total = study
    screen = _screen_all(p, SplitReport(components=ItemCount(total), manifests=(m,)))
    sites = training_sites(p, m)
    ctx = CompactContext(m.rotation, sites, None, frozenset(passed_senders(screen, m.rotation)))
    groups = [v.groups for v in _proxies(ctx, donor_variant())]
    modes = (
        ("clean", "low", "medium", "single", "miss", "false")
        if family == "standard"
        else ("clean",)
    )
    arms = {name: candidates(ctx, perturb(groups, name, index)) for name in modes}
    held = held_out(p, m)
    rows = []
    for layout in LAYOUTS:
        data = panel_layout(sites.panels, sites.panels[0], m.rotation.seed, Repetition(layout))
        for mode, (models, gaps, accepted) in arms.items():
            cache = {}
            for name, masses in models.items():
                model = histogram_model(data, masses, Switch(1))
                blob = encode_detector(model.detector)
                if blob not in cache:
                    cache[blob] = endpoints(held, detector_scores(model.detector, held.windows))
                rows.append(
                    {
                        "recipient": str(m.rotation.recipient),
                        "seed": int(m.rotation.seed),
                        "family": family,
                        "mode": mode,
                        "layout": layout,
                        "method": name,
                        "gaps": gaps,
                        "accepted": accepted,
                        "release": len(blob),
                        "positive": int((~held.benign).sum()),
                        "negative": int(held.benign.sum()),
                        **cache[blob],
                    }
                )
    return rows


def main() -> None:
    verify_development_data()
    p = load_programs()
    groups = build_components(p)
    rows = []
    for i, m in enumerate(reproduce_splits(p).manifests):
        if rotation_support(p, m).supported:
            rows.extend(evaluate(p, m, ("standard", i, len(groups))))
        for family in ("all", *FAMILIES):
            subset, _ = select(p, groups, m, family)
            if subset is not None:
                rows.extend(evaluate(p, subset, (family, i, len(groups))))
    Path("outputs/breadth.json").write_text(json.dumps(rows, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
