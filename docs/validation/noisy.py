"""Paired noise stress with bounded window shares and separate local adaptation."""

import json
from pathlib import Path

import numpy as np
from docs.validation.context import prefix

from fedcueguard.config import study_config
from fedcueguard.core.moments import (
    PerturbationSpec,
    gaussian_sigma,
    moment_with_noise,
    perturbed_moment,
)
from fedcueguard.datasets.programs import Programs, load_programs, verify_development_data
from fedcueguard.datasets.splits import SplitManifest, reproduce_splits
from fedcueguard.experiment.compact import (
    CompactContext,
    LayoutData,
    donor_variant,
    layout_data,
    rotation_context,
)
from fedcueguard.experiment.screen import screen_senders
from fedcueguard.experiment.studies.extensions.perturbations import _rotation_perturbation
from fedcueguard.experiment.support import measure, passed_senders, rotation_support
from fedcueguard.learning.ferns import (
    cell_ids,
    project,
    quantize,
    run_cells,
    score_windows,
    window_histogram,
)
from fedcueguard.protocol.donor import DonorField, SiteView, proxy_groups
from fedcueguard.types import (
    L2Sensitivity,
    Metric,
    OperatingPoint,
    Repetition,
    RotationLab,
    SplitRole,
    Switch,
)


def moments(
    context: CompactContext, spec: PerturbationSpec, rng: np.random.Generator | None = None
) -> list:
    views = tuple(
        SiteView(
            v.lab,
            v.cue,
            v.hosts,
            perturbed_moment(
                v.cue, v.hosts, RotationLab(rotation=context.rotation, lab=v.lab), spec
            )
            if rng is None
            else moment_with_noise(v.cue, v.hosts, rng, spec),
        )
        for v in context.sites.views
    )
    field = DonorField(views, context.passed, context.rotation)
    return [a.groups for a in proxy_groups(field, donor_variant(), context.sites.panels)]


def local(p: Programs, m: SplitManifest, data: LayoutData) -> tuple:
    names = tuple(n for n in m.roles[SplitRole.ADAPT] if n in p.benign)
    if not names or set(names).intersection(
        (*m.roles[SplitRole.TEST], *m.roles[SplitRole.CALIBRATION])
    ):
        raise ValueError("Missing or overlapping adaptation examples")
    panel = p.panels_of(p.rows_of(names))
    counts = run_cells(cell_ids(project(panel.windows, data.layout)), panel.lengths)
    rates = np.zeros(counts.cells)
    rates[counts.occupied] = counts.seen.mean(0)
    return rates, panel.windows


def perturb(
    data: LayoutData, groups: list, spec: PerturbationSpec, rng: np.random.Generator
) -> tuple:
    sums = []
    sigma = []
    for cov, g in zip(data.coverage, groups, strict=True):
        n = int(g.sum())
        if not 0 < n < len(g):
            raise ValueError("Empty group")
        sens = np.sqrt(2 * data.layout.shape[1] * (n**-2 + (len(g) - n) ** -2))
        std = gaussian_sigma(L2Sensitivity(float(sens)), spec.epsilon, spec.delta)
        raw = window_histogram(cov, g)
        sums.append(raw + rng.normal(0, std, raw.shape))
        sigma.append(std)
    return np.clip(np.mean(sums, axis=0), 0, 1), float(np.mean(sigma))


def compare(
    context: CompactContext, data: LayoutData, benign: np.ndarray, noisy: np.ndarray
) -> dict:
    pos, neg = noisy
    base = study_config().compact.smoothing
    result = {}
    for name, w in (
        ("shares", np.log((pos + base) / (neg + base))),
        ("local", -np.log(benign + base)),
        ("hybrid", np.log(pos + 0.05) - np.log(benign + base)),
    ):
        score = score_windows(data.scored, quantize(w).values())
        values, _ = measure(context.held, score)
        tail = values[OperatingPoint.POPULATION_TAIL]
        result[name] = {"coverage": tail[Metric.COVERAGE], "fpr": tail[Metric.FALSE_ALERTS]}
    return result


def direction(data: LayoutData, groups: list) -> np.ndarray:
    total = np.zeros(data.coverage[0].cells)
    for cov, g in zip(data.coverage, groups, strict=True):
        centered = cov.share - cov.share.mean(0)
        unit = centered / np.maximum(np.linalg.norm(centered, axis=1, keepdims=True), 1e-9)
        total[cov.occupied] += (g - g.mean()) @ unit
    return total


def distance(windows: np.ndarray, reference: np.ndarray) -> np.ndarray:
    from sklearn.metrics.pairwise import euclidean_distances

    patterns = np.unique(reference > 0, axis=0)
    return euclidean_distances(windows > 0, patterns).min(axis=1)


def sketch(context: CompactContext, data: LayoutData, signal: tuple, noise: np.ndarray) -> dict:
    signal, dist = signal
    lengths = np.r_[context.held.lengths, context.held.calibration]
    result = {}
    for channel, w in (
        ("pooled", signal + noise.sum(0) / np.sqrt(len(noise))),
        ("separate", signal + noise.sum(0)),
    ):
        z = score_windows(data.scored, quantize(w).values())
        avg = prefix(z, lengths)
        k = np.arange(1, len(z) + 1) - np.repeat(lengths.cumsum() - lengths, lengths)
        scale = np.maximum(np.std(w), 1e-9)
        mixed = prefix(dist + np.tanh(z / scale), lengths)
        for name, values in (
            ("raw", z),
            ("prefix", avg),
            ("damped", avg * k / (k + 1)),
            ("slower", avg * k / (k + 3)),
            ("reference", prefix(dist, lengths) * k / (k + 1)),
            ("fusion", mixed * k / (k + 1)),
            ("fusion_slow", mixed * k / (k + 3)),
            ("reference_slow", prefix(dist, lengths) * k / (k + 3)),
        ):
            tail = measure(context.held, values)[0][OperatingPoint.POPULATION_TAIL]
            result[channel + "_" + name] = {
                "coverage": tail[Metric.COVERAGE],
                "fpr": tail[Metric.FALSE_ALERTS],
            }
    return result


def study() -> list[dict]:
    verify_development_data()
    p = load_programs()
    s = reproduce_splits(p)
    screen = screen_senders(p, s)
    rows = []
    rules = study_config()
    for i, m in enumerate(s.manifests):
        if not rotation_support(p, m).supported:
            continue
        ctx = rotation_context(p, m, frozenset(passed_senders(screen, m.rotation)))
        data = layout_data(ctx, Repetition(rules.compact.first_layout))
        benign, ref = local(p, m, data)
        dist = distance(ctx.held.windows, ref)
        for eps in rules.perturbations.epsilons:
            spec = PerturbationSpec(eps, rules.perturbations.delta, Switch(0))
            scale = gaussian_sigma(L2Sensitivity(2.0), eps, spec.delta)
            for trial in range(5):
                groups = moments(ctx, spec)
                signal = direction(data, groups)
                rng = np.random.default_rng([759, i, trial])
                noisy, std = perturb(data, groups, spec, rng)
                noise = rng.normal(0, scale, (len(groups), len(signal)))
                extra = sketch(ctx, data, (signal, dist), noise)
                original = _rotation_perturbation(p, m, screen, spec)
                extra["original"] = {"coverage": original.tail, "fpr": original.false_alerts}
                rows.append(
                    {
                        "recipient": m.rotation.recipient,
                        "seed": m.rotation.seed,
                        "repeat": trial,
                        "epsilon": eps,
                        "sigma": std,
                        "metrics": {**compare(ctx, data, benign, noisy), **extra},
                    }
                )
    return rows


if __name__ == "__main__":
    Path("outputs/noisy.json").write_text(json.dumps(study(), indent=2, allow_nan=False) + "\n")
