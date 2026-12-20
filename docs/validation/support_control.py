"""Match each source class count to the Mirai holdout, admitting other Mirai components."""

import json
from pathlib import Path

import numpy as np
from docs.validation.family_transfer import evaluate, select

from fedcueguard.datasets.programs import Programs, load_programs, verify_development_data
from fedcueguard.datasets.splits import (
    SplitManifest,
    build_components,
    reproduce_splits,
)
from fedcueguard.types import (
    Architecture,
    SplitRole,
)


def matched_support(
    p: Programs, groups: tuple, m: SplitManifest, excluded: SplitManifest
) -> SplitManifest:
    owner = {p.hashes[k]: j for j, group in enumerate(groups) for k in group}
    roles = dict(excluded.roles)
    reserved = {owner[h] for role in (SplitRole.TEST, SplitRole.CALIBRATION) for h in roles[role]}
    rng = np.random.default_rng([3277, m.rotation.seed])
    for lab in Architecture:
        if lab == m.rotation.recipient:
            continue
        count = sum(h not in p.benign for h in roles[lab])
        pool = [h for h in m.roles[lab] if h not in p.benign and owner[h] not in reserved]
        selected = {pool[k] for k in rng.choice(len(pool), size=count, replace=False)}
        benign = {h for h in roles[lab] if h in p.benign}
        roles[lab] = tuple(h for h in m.roles[lab] if h in selected or h in benign)
        if len(roles[lab]) != len(excluded.roles[lab]):
            raise ValueError("Unmatched source support")
    flat = [owner[h] for hs in roles.values() for h in hs]
    if len(flat) != len(set(flat)):
        raise ValueError("Component crossover in support control")
    return SplitManifest(rotation=m.rotation, roles=roles)


def main() -> None:
    verify_development_data()
    p = load_programs()
    groups = build_components(p)
    rows = []
    for m in reproduce_splits(p).manifests:
        subset, _ = select(p, groups, m, "Mirai")
        matched = matched_support(p, groups, m, subset)
        rows.extend(evaluate(p, matched, "Mirai-eligible", len(groups)))
    Path("outputs/support_control.json").write_text(
        json.dumps(rows, allow_nan=False, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
