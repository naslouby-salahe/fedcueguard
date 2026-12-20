"""Exploratory simultaneous recipient and malware-family holdouts on whole components."""

import json
from collections import Counter
from pathlib import Path

import numpy as np
from docs.validation.proxy_guard import gate
from docs.validation.residual_host import site_targets

from fedcueguard.datasets.programs import Programs, load_programs, verify_development_data
from fedcueguard.datasets.splits import (
    SplitManifest,
    SplitReport,
    build_components,
    reproduce_splits,
)
from fedcueguard.experiment.adaptive.prefix_training import histogram_model, train_prefix
from fedcueguard.experiment.compact import layout_data, rotation_context
from fedcueguard.experiment.screen import _screen_all
from fedcueguard.experiment.support import held_out, passed_senders, training_sites
from fedcueguard.learning.adaptive_ferns import EpisodeMasses
from fedcueguard.learning.calibration import calibration_threshold, run_maxima
from fedcueguard.learning.residual import prefix_running_mean
from fedcueguard.protocol.detector import detector_scores
from fedcueguard.types import (
    Architecture,
    ItemCount,
    OperatingPoint,
    PrefixPlan,
    ReleaseFormat,
    Repetition,
    SplitRole,
    Switch,
)

CAL = 59
FAMILIES = ("Mirai", "DarkNexus", "Gafgyt", "Generic", "Tsunami")


def select(p: Programs, groups: tuple, m: SplitManifest, family: str) -> tuple:
    target = m.rotation.recipient
    rng = np.random.default_rng([m.rotation.seed, 7023])
    attack_rng = np.random.default_rng([m.rotation.seed, 7024])
    normal = []
    attacks = []
    banned = set()
    for j, group in enumerate(groups):
        members = [k for k in group if p.architectures[k] == target]
        labels = {p.families[k] for k in group}
        if family in labels:
            banned.add(j)
        if labels == {"Benign"} and members:
            normal.append((j, p.hashes[rng.choice(members)]))
        pos = [
            k
            for k in members
            if p.families[k] == family or (family == "all" and p.families[k] != "Benign")
        ]
        if pos:
            attacks.append((j, p.hashes[attack_rng.choice(pos)]))
    rng.shuffle(normal)
    if not attacks or len(normal) <= CAL:
        return None, len(normal)
    n = CAL if target == Architecture.ARM else 100
    cal = normal[:n]
    test = normal[n : n + 100] + attacks
    taken = {j for j, _ in cal + test}
    owner = {p.hashes[k]: j for j, g in enumerate(groups) for k in g}
    roles = {
        lab: tuple(h for h in m.roles[lab] if owner[h] not in taken | banned)
        for lab in Architecture
        if lab != target
    }
    roles.update(
        {
            SplitRole.ADAPT: (),
            SplitRole.CALIBRATION: tuple(h for _, h in cal),
            SplitRole.TEST: tuple(h for _, h in test),
        }
    )
    flat = [owner[h] for hs in roles.values() for h in hs]
    if len(flat) != len(set(flat)):
        raise ValueError("Component crossover")
    return SplitManifest(rotation=m.rotation, roles=roles), len(normal)


def evaluate(p: Programs, m: SplitManifest, family: str, total: int) -> list:
    screen = _screen_all(p, SplitReport(components=ItemCount(total), manifests=(m,)))
    sites = training_sites(p, m)
    held = held_out(p, m)
    lens = np.r_[held.lengths, held.calibration]
    source = Counter(
        p.families[p.positions[h]]
        for lab in Architecture
        if lab != m.rotation.recipient
        for h in m.roles[lab]
    )
    if source[family]:
        raise ValueError("Withheld family leaked into training")
    result = []
    ctx = rotation_context(p, m, frozenset(passed_senders(screen, m.rotation)))
    targets = site_targets(ctx, 1701)
    prevalence = float(np.mean(np.concatenate([t.groups["donor"] for t in targets])))
    data = layout_data(ctx, Repetition(5))
    models = {
        str(profile): train_prefix(sites, PrefixPlan(m.rotation, Repetition(5), profile), screen)
        for profile in (ReleaseFormat.RESIDUAL, ReleaseFormat.TRAFFIC_SOFT)
    }
    for name in ("donor", "traffic", "local_host"):
        labels = [t.groups[name] for t in targets]
        models[name] = histogram_model(data, [EpisodeMasses(g, 1 - g) for g in labels], Switch(1))
    models["guard"] = histogram_model(
        data, [gate(t.groups["donor"], t.probs["donor"]) for t in targets], Switch(1)
    )
    for profile, model in models.items():
        raw = detector_scores(model.detector, held.windows)
        pref = prefix_running_mean(raw, lens, ItemCount(0))
        cal = run_maxima(pref, lens)[len(held.lengths) :]
        for size in sorted({15, 30, CAL, len(cal)}):
            cut = calibration_threshold(cal[:size], OperatingPoint.POPULATION_TAIL)
            record = {
                "recipient": str(m.rotation.recipient),
                "seed": int(m.rotation.seed),
                "family": family,
                "method": str(profile),
                "source": dict(source),
                "proxy_share": prevalence,
                "senders": len(passed_senders(screen, m.rotation)),
                "cal": size,
                "test_neg": int(held.benign.sum()),
                "test_pos": int((~held.benign).sum()),
                "threshold": cut,
            }
            if cut is not None:
                flags = pref[: held.lengths.sum()] > cut
                hits = np.add.reduceat(flags, np.cumsum(held.lengths) - held.lengths)
                record.update(
                    coverage=float((hits / held.lengths)[~held.benign].mean()),
                    hit=float((hits[~held.benign] > 0).mean()),
                    fpr=float((hits[held.benign] > 0).mean()),
                )
            result.append(record)
    return result


def main() -> None:
    verify_development_data()
    p = load_programs()
    groups = build_components(p)
    rows = []
    missing = []
    available = {}
    for m in reproduce_splits(p).manifests:
        for family in ("all", *FAMILIES):
            subset, n = select(p, groups, m, family)
            available[str(m.rotation.recipient)] = n
            if subset is None:
                missing.append([str(m.rotation.recipient), int(m.rotation.seed), family])
                continue
            rows.extend(evaluate(p, subset, family, len(groups)))
    Path("outputs/family_transfer.json").write_text(
        json.dumps(
            {"normal_components": available, "missing": missing, "rows": rows},
            allow_nan=False,
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
