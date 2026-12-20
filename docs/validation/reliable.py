"""Source-only reliability controls for the existing weighted histogram protocol."""

from collections import defaultdict

import numpy as np
from docs.validation.proxy_guard import gate

from fedcueguard.core.partition import gap_cut, traffic_groups
from fedcueguard.experiment.adaptive.prefix_training import source_probability
from fedcueguard.learning.adaptive_ferns import EpisodeMasses
from fedcueguard.learning.residual import guarded_masses, residual_masses
from fedcueguard.types import ItemCount

INNER_BASE = 10000
SUPPORT = 0.2
MIDPOINT = 0.5
ESS = 0.8
LIMIT = 0.05


def bounded(g: np.ndarray, p: np.ndarray) -> EpisodeMasses:
    residual = np.minimum(np.square(g - p), 0.25)
    weights = np.ones_like(residual)
    for group in (g == 0, g == 1):
        if group.any():
            r = residual[group]
            floor = max(0.1, r.std() * np.sqrt(ESS / (1 - ESS)) - r.mean())
            weights[group] = floor + r
    return EpisodeMasses(g * weights, (1 - g) * weights)


def balance(mass: EpisodeMasses) -> EpisodeMasses:
    return EpisodeMasses(
        *(v / np.sqrt(max(v.sum(), 1e-12)) for v in (mass.positive, mass.negative))
    )


def arms(site: tuple, target: tuple, seed: tuple) -> dict:
    view, panel = site
    g, p = target
    traffic = traffic_groups(view.cue)
    local = gap_cut(view.hosts.astype(np.int64) @ view.moment)
    rare = min(g.mean(), 1 - g.mean()) < SUPPORT
    noisy = np.mean(np.square(g - p)) > LIMIT
    repair = np.where(local == (p >= MIDPOINT), local, g) if noisy else g
    prob = p if np.array_equal(repair, g) else source_probability(panel, repair, *seed)
    safe = bounded(repair, prob)
    if np.mean(np.square(repair - prob)) > LIMIT:
        safe = EpisodeMasses(repair, 1 - repair)
    fallback = EpisodeMasses(traffic, 1 - traffic)
    adaptive = fallback if rare else safe
    return {
        "plain": EpisodeMasses(g, 1 - g),
        "traffic": fallback,
        "residual": residual_masses(g, p),
        "guard": gate(g, p),
        "bounded": bounded(g, p),
        "repair": safe,
        "adaptive": adaptive,
        "balanced": balance(adaptive),
    }


def corrupt(g: np.ndarray, cue: np.ndarray, mode: str, rng: np.random.Generator) -> np.ndarray:
    u = rng.random(len(g))
    if mode == "clean":
        return g
    rate = 0.1 if mode.endswith("10") else 0.2
    mask = u < rate
    if mode.startswith("cluster"):
        order = np.argsort(cue, kind="stable")
        mask = np.zeros(len(g), bool)
        mask[np.roll(order, int(u[0] * len(g)))[: round(rate * len(g))]] = True
    return np.where(mask, 1 - g, g)


def targets(ctx: object, proxies: tuple, scenario: tuple) -> dict:

    out = defaultdict(list)
    gaps = []
    pairs = []
    mode, repeat, index = scenario
    for j, (view, panel, proxy) in enumerate(
        zip(ctx.sites.views, ctx.sites.panels, proxies, strict=True)
    ):
        rng = np.random.default_rng([8001, repeat, index, j])
        g = corrupt(proxy.groups, view.cue, mode, rng)
        seed = (ctx.rotation.seed, ItemCount(j))
        prob = source_probability(panel, g, *seed)
        pairs.append((g, prob))
        gaps.append(separation(residual_masses(g, prob), prob))
        for name, mass in arms((view, panel), (g, prob), seed).items():
            out[name].append(mass)
    if index < INNER_BASE:
        out["guarded-residual"] = guarded_masses(pairs)
        out["root"] = [balance(m) for m in out["plain"]]
        out["safeguard"] = out[safeguard(gaps, out["plain"])]
    return out


def separation(mass: EpisodeMasses, p: np.ndarray) -> float:
    if not mass.positive.sum() or not mass.negative.sum():
        return 0.0
    return float(np.average(p, weights=mass.positive) - np.average(p, weights=mass.negative))


def safeguard(gaps: list, plain: list) -> str:
    if min(gaps) > 0 and np.median(gaps) > MIDPOINT:
        return "residual"
    if all(m.positive.mean() < SUPPORT for m in plain):
        return "root"
    return "plain"
