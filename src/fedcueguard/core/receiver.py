from collections.abc import Sequence

import numpy as np

from fedcueguard.core.cue import mean_ranks, standardize
from fedcueguard.core.partition import gap_cut
from fedcueguard.core.permutation import permuted_panel, tail_test
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    ExchangeSide,
    FloatMatrix,
    FloatVector,
    FrozenRecord,
    IntVector,
    ItemCount,
    PermutationStatus,
    RotationLab,
    Share,
    TargetSource,
    TargetValue,
)


class ReceiverResult(FrozenRecord):
    source: TargetSource
    qualifying_rows: ItemCount
    groups: tuple[Share, ...]
    target: tuple[TargetValue, ...]


def _values(target: FloatVector) -> tuple[TargetValue, ...]:
    return tuple(TargetValue(value.item()) for value in standardize(target).flat)


def _result(
    source: TargetSource, rows: ItemCount, groups: FloatVector, target: FloatVector
) -> ReceiverResult:
    return ReceiverResult(
        source=source,
        qualifying_rows=rows,
        groups=tuple(Share(value.item()) for value in groups.flat),
        target=_values(target),
    )


def _pooled(hosts: FloatMatrix, moments: Sequence[IntVector]) -> FloatVector:
    total = np.stack(moments).sum(axis=0, dtype=np.int64)
    return gap_cut(hosts.astype(np.int64) @ total)


@step
def pooled_target(
    cue: FloatVector, hosts: FloatMatrix, moments: Sequence[IntVector]
) -> tuple[TargetValue, ...]:
    return _values(standardize(_pooled(hosts, moments)) + standardize(standardize(cue)))


@step
def rank_target(cue: FloatVector) -> tuple[TargetValue, ...]:
    return _values(mean_ranks(standardize(cue)))


@step
def receive(
    cue: FloatVector, hosts: FloatMatrix, moments: Sequence[IntVector], provider: RotationLab
) -> ReceiverResult:
    groups = _pooled(hosts, moments) if moments else np.empty(0)
    return check_partition(cue, groups, provider)


@step
def check_partition(cue: FloatVector, groups: FloatVector, provider: RotationLab) -> ReceiverResult:
    unit = standardize(cue)
    ranks = mean_ranks(unit)
    if not groups.size:
        return _result(TargetSource.NO_PEER, ItemCount(0), np.empty(0), ranks)
    field = standardize(groups)
    panel = permuted_panel(unit, provider, ExchangeSide.RECEIVER)
    outcome = tail_test(panel @ field, ExchangeSide.RECEIVER)
    if outcome.status is PermutationStatus.PASSED:
        target = field + standardize(unit)
        return _result(TargetSource.PARTITION, outcome.qualifying_rows, groups, target)
    return _result(TargetSource.REJECTED, outcome.qualifying_rows, groups, ranks)
