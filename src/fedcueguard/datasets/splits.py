import hashlib
import json
from functools import partial

import numpy as np
from numpy.typing import NDArray

from fedcueguard.config import (
    DataContract,
    DevelopmentTables,
    SplitRules,
    study_config,
)
from fedcueguard.datasets.parquet import ProgramSource
from fedcueguard.datasets.programs import Programs
from fedcueguard.runtime.logs import stage, step
from fedcueguard.runtime.reuse import code_fingerprint, reuse
from fedcueguard.types import (
    Architecture,
    CachedStage,
    Components,
    DataIntegrityError,
    FileDigest,
    FrozenRecord,
    ItemCount,
    ManifestDigests,
    ProgramHash,
    ProgramIndex,
    RoleMembers,
    RoleName,
    Rotation,
    SciencePackage,
    Seed,
    SplitRole,
    TextEncoding,
)


class SplitManifest(FrozenRecord):
    rotation: Rotation
    roles: RoleMembers


class SplitReport(FrozenRecord):
    components: ItemCount
    manifests: tuple[SplitManifest, ...]


class _SplitInputs(FrozenRecord):
    code: FileDigest | None
    tables: DevelopmentTables
    contract: DataContract
    rules: SplitRules
    expected: ManifestDigests


def unit_profiles(programs: Programs | ProgramSource) -> NDArray[np.float32]:
    profiles = np.concatenate((programs.traffic, programs.syscalls), axis=1)
    damped = np.sign(profiles) * np.log1p(np.abs(profiles))
    norms = np.linalg.norm(damped, axis=1, keepdims=True) + study_config().split.norm_floor
    return (damped / norms).astype(np.float32)


def _lowest_connected(
    rows: NDArray[np.intp], columns: NDArray[np.intp], size: ItemCount
) -> NDArray[np.intp]:
    lowest = np.arange(size, dtype=np.intp)
    while True:
        before = lowest.copy()
        np.minimum.at(lowest, rows, lowest[columns])
        lowest = lowest[lowest]
        if np.array_equal(before, lowest):
            return lowest


@stage
def build_components(programs: Programs) -> Components:
    rules = study_config().split
    profiles = unit_profiles(programs)
    rows: list[NDArray[np.intp]] = []
    columns: list[NDArray[np.intp]] = []
    for start in range(0, len(programs.hashes), rules.block_rows):
        block = profiles[start : start + rules.block_rows] @ profiles.T
        near, other = np.nonzero(block >= np.float32(rules.similarity))
        rows.append(near + start)
        columns.append(other)
    size = ItemCount(len(programs.hashes))
    lowest = _lowest_connected(np.concatenate(rows), np.concatenate(columns), size)
    order = np.argsort(lowest, kind="stable")
    starts = np.flatnonzero(np.diff(lowest[order])) + 1
    return tuple(
        tuple(ProgramIndex(member.item()) for member in part.flat)
        for part in np.split(order, starts)
    )


def _holdout_role(share: np.float64) -> SplitRole:
    rules = study_config().split
    if share < rules.adaptation_below:
        return SplitRole.ADAPT
    return SplitRole.CALIBRATION if share < rules.calibration_below else SplitRole.TEST


def _rank(seed: Seed, role: RoleName, name: ProgramHash) -> tuple[FileDigest, ProgramHash]:
    text = f"{seed}:{role}:{name}".encode(TextEncoding.UTF8)
    return FileDigest(hashlib.sha256(text).hexdigest()), name


def _holdout_candidates(
    programs: Programs, group: tuple[ProgramIndex, ...], recipient: Architecture, role: SplitRole
) -> list[ProgramHash]:
    names = [programs.hashes[i] for i in group if programs.architectures[i] is recipient]
    if role is SplitRole.CALIBRATION:
        return [name for name in names if name in programs.benign]
    return names


def _draw(
    programs: Programs,
    group: tuple[ProgramIndex, ...],
    recipient: Architecture,
    generator: np.random.Generator,
) -> tuple[Architecture, list[ProgramHash]] | None:
    sites = sorted({programs.architectures[i] for i in group} - {recipient})
    if not sites:
        return None
    site = sites[generator.integers(len(sites))]
    return site, [programs.hashes[i] for i in group if programs.architectures[i] is site]


@step
def split_programs(programs: Programs, groups: Components, rotation: Rotation) -> SplitManifest:
    generator = np.random.default_rng(rotation.seed)
    shares = generator.random(len(groups))
    sites = [site for site in Architecture if site is not rotation.recipient]
    parts: dict[RoleName, list[ProgramHash]] = {role: [] for role in (*sites, *SplitRole)}
    for group, share in zip(groups, shares.flat, strict=True):
        if share < study_config().split.training_below:
            drawn = _draw(programs, group, rotation.recipient, generator)
        else:
            role = _holdout_role(share)
            drawn = role, _holdout_candidates(programs, group, rotation.recipient, role)
        if drawn and drawn[1]:
            chosen = min(drawn[1], key=partial(_rank, rotation.seed, drawn[0]))
            parts[drawn[0]].append(chosen)
    roles = {role: tuple(sorted(names)) for role, names in parts.items()}
    return SplitManifest(rotation=rotation, roles=roles)


def manifest_digest(manifest: SplitManifest) -> FileDigest:
    text = json.dumps(dict(manifest.roles), sort_keys=True)
    return FileDigest(hashlib.sha256(text.encode(TextEncoding.UTF8)).hexdigest())


def _compute_splits(programs: Programs) -> SplitReport:
    groups = build_components(programs)
    manifests: list[SplitManifest] = []
    for seed, expected in study_config().expected_manifests.items():
        for recipient, digest in expected.items():
            rotation = Rotation(seed=seed, recipient=recipient)
            manifest = split_programs(programs, groups, rotation)
            if manifest_digest(manifest) != digest:
                raise DataIntegrityError(f"Split for seed {seed}, recipient {recipient} differs")
            manifests.append(manifest)
    return SplitReport(components=ItemCount(len(groups)), manifests=tuple(manifests))


@step
def deduplicate_runs(programs: Programs, names: tuple[ProgramHash, ...]) -> tuple[ProgramHash, ...]:
    groups = build_components(programs)
    owner = {
        programs.hashes[member]: index for index, group in enumerate(groups) for member in group
    }
    seen: set[ItemCount] = set()
    kept: list[ProgramHash] = []
    for name in names:
        component = ItemCount(owner[name])
        if component not in seen:
            seen.add(component)
            kept.append(name)
    return tuple(kept)


@stage
def reproduce_splits(programs: Programs) -> SplitReport:
    config = study_config()
    inputs = _SplitInputs(
        code=code_fingerprint((SciencePackage.DATASETS,)),
        tables=config.tables,
        contract=config.contract,
        rules=config.split,
        expected=config.expected_manifests,
    )
    return reuse(CachedStage.SPLITS, inputs, SplitReport, partial(_compute_splits, programs))
