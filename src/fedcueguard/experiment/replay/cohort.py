from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from fedcueguard.config import replay_config, study_config
from fedcueguard.datasets.parquet import (
    call_indices,
    complementary_sources,
    sampling_draws,
    traffic_blocks,
)
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import unit_profiles
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    Architecture,
    BoolVector,
    DataIntegrityError,
    FloatMatrix,
    IntVector,
    ProgramHash,
    WindowMatrix,
)


@dataclass(frozen=True, slots=True)
class TransferCohort:
    windows: FloatMatrix
    lengths: IntVector
    families: NDArray[np.str_]
    distant: BoolVector


@dataclass(frozen=True, slots=True)
class ReplayInputs:
    extra: dict[Architecture, TransferCohort]
    positions: dict[ProgramHash, IntVector]
    first: dict[ProgramHash, WindowMatrix]


@step
def complementary(programs: Programs) -> dict[Architecture, TransferCohort]:
    calls = call_indices()
    rng = np.random.default_rng(study_config().contract.sampling_seed)
    dev = unit_profiles(programs)
    seen: set[ProgramHash] = set()
    extra: dict[Architecture, TransferCohort] = {}
    for lab in Architecture:
        source, windows = complementary_sources(lab, calls, rng)
        names = {ProgramHash(item.item()) for item in source.names.flat}
        if (
            len(names) != len(source.names)
            or not names.isdisjoint(programs.hashes)
            or not names.isdisjoint(seen)
        ):
            raise DataIntegrityError(f"Overlapping complementary programs for {lab}")
        seen.update(names)
        blocks = np.array_split(unit_profiles(source), replay_config().batches)
        nearest: WindowMatrix = np.concatenate([(block @ dev.T).max(axis=1) for block in blocks])
        extra[lab] = TransferCohort(
            windows.windows.astype(np.float64),
            np.bincount(windows.owners),
            source.families,
            nearest < study_config().split.similarity,
        )
    if len(seen) != replay_config().complementary_size:
        raise DataIntegrityError(f"Unexpected complementary population: {len(seen)}")
    return extra


@step
def load_replay(programs: Programs) -> ReplayInputs:
    contract = study_config().contract
    rng = np.random.default_rng(contract.sampling_seed)
    positions: dict[ProgramHash, IntVector] = {}
    first: dict[ProgramHash, WindowMatrix] = {}
    for lab in Architecture:
        draws = sampling_draws(lab, programs.positions, rng)
        for name, values in draws.items():
            positions[name] = np.argsort(values)[: contract.windows_per_program]
        if lab is not Architecture.ARM:
            _, totals = traffic_blocks(lab, programs.positions)
            for name, total in totals.items():
                first[name] = np.vstack(total.blocks)[: contract.windows_per_program]
            del totals
    return ReplayInputs(complementary(programs), positions, first)
