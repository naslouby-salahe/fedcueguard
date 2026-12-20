"""Nested source architecture validation, followed by fixed outer perturbations."""

import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from docs.validation.family_transfer import select
from docs.validation.reliable import INNER_BASE, targets
from docs.validation.support_control import matched_support

from fedcueguard.datasets.programs import load_programs, verify_development_data
from fedcueguard.datasets.splits import SplitReport, build_components, reproduce_splits
from fedcueguard.experiment.adaptive.prefix_training import histogram_model, train_prefix
from fedcueguard.experiment.compact import (
    CompactContext,
    _adaptation,
    _proxies,
    donor_variant,
    panel_layout,
    support_bytes,
)
from fedcueguard.experiment.screen import _screen_all
from fedcueguard.experiment.support import (
    Sites,
    held_out,
    passed_senders,
    rotation_support,
    training_sites,
)
from fedcueguard.learning.calibration import calibration_threshold, run_maxima
from fedcueguard.learning.ferns import adapt_negative, evidence_weights, quantize
from fedcueguard.learning.residual import prefix_running_mean
from fedcueguard.protocol.detector import (
    Detector,
    decode_detector,
    detector_scores,
    encode_detector,
)
from fedcueguard.protocol.weighted import exchange_histograms
from fedcueguard.types import (
    ItemCount,
    OperatingPoint,
    PrefixPlan,
    ReleaseFormat,
    Repetition,
    Share,
    SplitRole,
    Switch,
)

CAL = 59


def fit(ctx: CompactContext, scenarios: list, reference: object = None) -> list:
    proxies = _proxies(ctx, donor_variant())
    data = panel_layout(ctx.sites.panels, ctx.sites.panels[0], ctx.rotation.seed, Repetition(5))
    models = []
    for scenario in scenarios:
        for name, masses in targets(ctx, proxies, scenario).items():
            model = histogram_model(data, masses, Switch(1))

            meta = {
                "mode": scenario[0],
                "repeat": scenario[1],
                "method": name,
                "release": len(encode_detector(model.detector)),
                "upload": model.upload,
                "donor": sum(v.payload for v in proxies),
                "masks": support_bytes(ctx.sites.panels),
                "control": {"safeguard": 3, "guarded-residual": 2}.get(name, 0) * len(masses),
            }
            models.append((meta, model.detector))
            if reference is not None and scenario[0] == "clean" and name == "residual":
                pooled = exchange_histograms(data.coverage, masses, Switch(1))
                local = adapt_negative(
                    pooled.summary, _adaptation(data.layout, reference), Share(0.25)
                )
                raw = Detector(data.layout, quantize(evidence_weights(local)), None)
                model_local = decode_detector(encode_detector(raw))
                models.append(
                    (
                        {**meta, "method": "personal", "release": len(encode_detector(raw))},
                        model_local,
                    )
                )
    return models


def score(panel: object, split: tuple, models: list) -> list:
    lengths, benign, cal = split
    starts = np.cumsum(lengths) - lengths
    rows = []
    for meta, model in models:
        raw = detector_scores(model, panel.windows)
        pref = prefix_running_mean(raw, lengths, ItemCount(0))
        maxima = run_maxima(pref, lengths)
        for size in sorted({CAL, len(cal)}):
            cut = calibration_threshold(maxima[cal[:size]], OperatingPoint.POPULATION_TAIL)
            if cut is None:
                raise ValueError("Insufficient calibration")
            hits = np.add.reduceat(pref > cut, starts)[: len(benign)]
            rows.append(
                {
                    **meta,
                    "cal": size,
                    "cut": float(cut),
                    "sha256": hashlib.sha256(
                        encode_detector(Detector(model.layout, model.levels, cut))
                    ).hexdigest(),
                    "coverage": float((hits[~benign] / lengths[: len(benign)][~benign]).mean()),
                    "fpr": float((hits[benign] > 0).mean()),
                    "positive": int((~benign).sum()),
                    "negative": int(benign.sum()),
                }
            )
    return rows


def inner(ctx: CompactContext, p: object, m: object) -> tuple:
    rows = []
    utility = defaultdict(list)
    sites = ctx.sites
    for j, view in enumerate(sites.views):
        normal = np.array([h in p.benign for h in m.roles[view.lab]])
        if normal.sum() <= CAL or normal.all():
            continue
        cal = np.random.default_rng(m.rotation.seed).permutation(np.flatnonzero(normal))[:CAL]
        source = Sites(*(v[:j] + v[j + 1 :] for v in (sites.views, sites.panels)))
        fold = CompactContext(ctx.rotation, source, None, ctx.passed - {view.lab})
        models = fit(fold, [(mode, 0, INNER_BASE + j) for mode in ("clean", "iid10")])
        panel = sites.panels[j]
        test = np.delete(np.arange(len(normal)), cal)
        order = np.r_[test, cal]
        subset = p.panels_of(p.rows_of(tuple(m.roles[view.lab][k] for k in order)))
        split = (subset.lengths, normal[test], np.arange(len(test), len(panel.lengths)))
        for row in score(subset, split, models):
            rows.append({"validation": str(view.lab), **row})
            utility[row["method"]].append(row["coverage"] - row["fpr"])
    if not utility:
        raise ValueError("No validation domain")
    return max(utility, key=lambda k: min(utility[k])), rows


def rotation(p: object, m: object, study: tuple, owner: dict) -> dict:
    case, index = study
    ids = [owner[h] for values in m.roles.values() for h in values]
    if len(ids) != len(set(ids)):
        raise ValueError("Repeated component")
    screen = _screen_all(
        p, SplitReport(components=ItemCount(len(set(owner.values()))), manifests=(m,))
    )
    sites = training_sites(p, m)
    ctx = CompactContext(m.rotation, sites, None, frozenset(passed_senders(screen, m.rotation)))
    choice, validation = inner(ctx, p, m)
    scenarios = [("clean", 0, index)]
    if case == "standard":
        scenarios.extend(
            (mode, r, index)
            for mode in ("iid10", "cluster10", "iid20", "cluster20")
            for r in range(3)
        )
    names = tuple(h for h in m.roles[SplitRole.ADAPT] if h in p.benign)
    reference = p.panels_of(p.rows_of(names)) if names else None
    models = fit(ctx, scenarios, reference)
    plan = PrefixPlan(m.rotation, Repetition(5), ReleaseFormat.GUARDED_RESIDUAL)
    deployed = train_prefix(sites, plan, screen)
    candidate = next(
        model
        for meta, model in models
        if meta["method"] == "guarded-residual" and meta["mode"] == "clean"
    )
    if encode_detector(candidate) != encode_detector(deployed.detector):
        raise ValueError("Production mismatch")
    held = held_out(p, m)
    n = len(held.lengths)
    lengths = np.r_[held.lengths, held.calibration]
    rows = score(held, (lengths, held.benign, np.arange(n, len(lengths))), models)
    return {
        "case": case,
        "recipient": str(m.rotation.recipient),
        "seed": int(m.rotation.seed),
        "choice": choice,
        "inner": validation,
        "outer": rows,
    }


def main() -> None:
    verify_development_data()
    p = load_programs()
    groups = build_components(p)
    owner = {p.hashes[k]: i for i, g in enumerate(groups) for k in g}
    records = []
    for i, m in enumerate(reproduce_splits(p).manifests):
        if rotation_support(p, m).supported:
            records.append(rotation(p, m, ("standard", i), owner))
        excluded, _ = select(p, groups, m, "Mirai")
        if excluded is not None:
            for case, manifest in (
                ("excluded", excluded),
                ("scarce", matched_support(p, groups, m, excluded)),
            ):
                records.append(rotation(p, manifest, (case, i), owner))
        Path("outputs/nested.json").write_text(json.dumps(records, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
