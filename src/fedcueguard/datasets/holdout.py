from collections.abc import Iterator, Mapping
from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport, build_components
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    Architecture,
    Components,
    DataIntegrityError,
    IntVector,
    ItemCount,
    ProgramCase,
    ProgramHash,
    RoleMembers,
    RoleName,
    Rotation,
    SplitRole,
    TrafficFamily,
)


def _validate(roles: RoleMembers, owner: Mapping[ProgramHash, ItemCount]) -> None:
    ids = [owner[h] for group in roles.values() for h in group]
    if len(ids) != len(set(ids)):
        raise DataIntegrityError("Family holdout repeats a similarity component")


def _recipient(
    programs: Programs, groups: Components, rotation: Rotation
) -> tuple[list[ProgramHash], list[ProgramHash]]:
    rules = study_config().generalization
    rng = np.random.default_rng([rotation.seed, rules.benign_stream])
    attack_rng = np.random.default_rng([rotation.seed, rules.attack_stream])
    benign: list[ProgramHash] = []
    attacks: list[ProgramHash] = []
    for group in groups:
        members = [k for k in group if programs.architectures[k] == rotation.recipient]
        if not members:
            continue
        if all(programs.families[k] == TrafficFamily.BENIGN for k in group):
            benign.append(programs.hashes[rng.choice(members)])
        positive = [k for k in members if programs.families[k] == rules.source_family]
        if positive:
            attacks.append(programs.hashes[attack_rng.choice(positive)])
    rng.shuffle(benign)
    return benign, attacks


@step
def exclude_family(
    programs: Programs,
    groups: Components,
    manifest: SplitManifest,
    owner: Mapping[ProgramHash, ItemCount],
) -> SplitManifest | None:
    target = manifest.rotation.recipient
    rules = study_config().generalization
    benign, attacks = _recipient(programs, groups, manifest.rotation)
    n = rules.arm_calibration if target == Architecture.ARM else rules.calibration_size
    if not attacks or len(benign) <= n:
        return None
    roles: dict[RoleName, tuple[ProgramHash, ...]] = {
        SplitRole.ADAPT: (),
        SplitRole.CALIBRATION: tuple(benign[:n]),
        SplitRole.TEST: tuple(benign[n : n + rules.calibration_size] + attacks),
    }
    banned = {owner[h] for names in roles.values() for h in names}
    banned.update(
        owner[h]
        for h, f in zip(programs.hashes, programs.families, strict=True)
        if f == rules.source_family
    )
    for lab in Architecture:
        if lab != target:
            roles[lab] = tuple(h for h in manifest.roles[lab] if owner[h] not in banned)
    _validate(roles, owner)
    return SplitManifest(rotation=manifest.rotation, roles=roles)


@step
def match_support(
    programs: Programs,
    manifest: SplitManifest,
    excluded: SplitManifest,
    owner: Mapping[ProgramHash, ItemCount],
) -> SplitManifest:
    roles = dict(excluded.roles)
    reserved = {owner[h] for role in (SplitRole.TEST, SplitRole.CALIBRATION) for h in roles[role]}
    rng = np.random.default_rng(
        [study_config().generalization.support_stream, manifest.rotation.seed]
    )
    for lab in Architecture:
        if lab == manifest.rotation.recipient:
            continue
        available = tuple(h for h in manifest.roles[lab] if owner[h] not in reserved)
        roles[lab] = _match_site(programs, roles[lab], available, rng)
        if len(roles[lab]) != len(excluded.roles[lab]):
            raise DataIntegrityError("Unmatched source support")
    _validate(roles, owner)
    return SplitManifest(rotation=manifest.rotation, roles=roles)


def _match_site(
    programs: Programs,
    kept: tuple[ProgramHash, ...],
    available: tuple[ProgramHash, ...],
    rng: np.random.Generator,
) -> tuple[ProgramHash, ...]:
    count = sum(h not in programs.benign for h in kept)
    pool = [h for h in available if h not in programs.benign]
    picks: IntVector = rng.choice(len(pool), size=count, replace=False)
    selected = {pool[k] for k in picks.flat}
    benign = {h for h in kept if h in programs.benign}
    return tuple(h for h in available if h in selected or h in benign)


@dataclass(frozen=True, slots=True)
class ProgramSplit:
    case: ProgramCase
    manifest: SplitManifest
    index: ItemCount


def program_splits(programs: Programs, splits: SplitReport) -> Iterator[ProgramSplit]:
    groups = build_components(programs)
    owner = {programs.hashes[k]: ItemCount(i) for i, g in enumerate(groups) for k in g}
    for i, manifest in enumerate(splits.manifests):
        yield ProgramSplit(ProgramCase.STANDARD, manifest, ItemCount(i))
        excluded = exclude_family(programs, groups, manifest, owner)
        if excluded is not None:
            yield ProgramSplit(ProgramCase.EXCLUDED, excluded, ItemCount(i))
            matched = match_support(programs, manifest, excluded, owner)
            yield ProgramSplit(ProgramCase.SCARCE, matched, ItemCount(i))
