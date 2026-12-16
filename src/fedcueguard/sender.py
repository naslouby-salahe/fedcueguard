import numpy as np
from numpy.typing import NDArray

from fedcueguard.config import design_config
from fedcueguard.datasets import Programs
from fedcueguard.runtime.logs import emit, stage, step
from fedcueguard.splits import SplitReport
from fedcueguard.types import (
    Architecture,
    FloatMatrix,
    FloatVector,
    FrozenRecord,
    ItemCount,
    LogEvent,
    LogField,
    LogLevel,
    Sender,
    SenderStatus,
)


class SenderResult(FrozenRecord):
    sender: Sender
    qualifying_rows: ItemCount
    status: SenderStatus


class SenderReport(FrozenRecord):
    passed: ItemCount
    results: tuple[SenderResult, ...]


def standardize(values: FloatVector) -> FloatVector:
    deviations = values - values.mean()
    spread = np.std(values, dtype=np.float64)
    if spread <= design_config().sender.spread_floor:
        return np.zeros_like(values)
    return deviations / spread


def _generator(sender: Sender) -> np.random.Generator:
    architectures = list(Architecture)
    labs = [lab for lab in architectures if lab is not sender.rotation.recipient]
    seed = [
        sender.rotation.seed,
        architectures.index(sender.rotation.recipient),
        labs.index(sender.lab),
        design_config().sender.stream,
    ]
    return np.random.default_rng(seed)


@step
def screen_sender(cue: FloatVector, hosts: FloatMatrix, sender: Sender) -> SenderResult:
    rules = design_config().sender
    observed = standardize(cue)
    generator = _generator(sender)
    panel: NDArray[np.float64] = np.tile(observed, (rules.permutations, 1))
    for row in range(1, rules.permutations):
        panel[row] = generator.permutation(observed)
    energies = np.square(panel @ hosts / len(observed)).sum(axis=1)
    rows = ItemCount(energies[energies >= energies[0] - rules.tie_tolerance].size)
    status = SenderStatus.PASSED if rows <= rules.passing_rows else SenderStatus.REJECTED
    return SenderResult(sender=sender, qualifying_rows=rows, status=status)


@stage
def screen_senders(programs: Programs, splits: SplitReport) -> SenderReport:
    index = {name: row for row, name in enumerate(programs.hashes)}
    hosts = (programs.syscalls > 0).astype(np.float64)
    results: list[SenderResult] = []
    for manifest in splits.manifests:
        for lab in Architecture:
            if lab is manifest.rotation.recipient:
                continue
            rows = [index[name] for name in manifest.roles[lab]]
            sender = Sender(rotation=manifest.rotation, lab=lab)
            results.append(screen_sender(programs.cues[rows], hosts[rows], sender))
    passed = ItemCount(sum(result.status is SenderStatus.PASSED for result in results))
    emit(
        LogLevel.INFO,
        LogEvent.SENDERS_SCREENED,
        {LogField.TOTAL: ItemCount(len(results)), LogField.PASSED: passed},
    )
    return SenderReport(passed=passed, results=tuple(results))
