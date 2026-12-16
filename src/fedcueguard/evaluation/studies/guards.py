from collections.abc import Mapping, Sequence
from statistics import fmean

from fedcueguard.evaluation.compact import mean_metrics
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    Architecture,
    ByteCount,
    FitMetrics,
    FrozenRecord,
    GuardArm,
    GuardFault,
    ItemCount,
    MeanBytes,
    Means,
    Repetition,
    Rotation,
    Switch,
    TargetSource,
)


class GuardCondition(FrozenRecord):
    provider: Architecture
    fault: GuardFault
    repetition: Repetition
    planned: tuple[Architecture, ...]
    senders: tuple[Architecture, ...]
    source: TargetSource
    payload: ByteCount
    metrics: Mapping[GuardArm, FitMetrics]


class RotationGuards(FrozenRecord):
    rotation: Rotation
    supported: Switch
    conditions: tuple[GuardCondition, ...]


class GuardSummary(FrozenRecord):
    fault: GuardFault
    fits: ItemCount
    mean_payload: MeanBytes
    fallbacks: ItemCount
    single_peer: ItemCount
    arms: Mapping[GuardArm, Means]


class GuardReport(FrozenRecord):
    supported_fits: ItemCount
    faults: tuple[GuardSummary, ...]
    results: tuple[RotationGuards, ...]


def _summary(fault: GuardFault, conditions: Sequence[GuardCondition]) -> GuardSummary:
    chosen = [item for item in conditions if item.fault is fault]
    kept = [item for item in chosen if item.source is TargetSource.PARTITION]
    return GuardSummary(
        fault=fault,
        fits=ItemCount(len(chosen)),
        mean_payload=MeanBytes(fmean(item.payload for item in chosen)),
        fallbacks=ItemCount(len(chosen) - len(kept)),
        single_peer=ItemCount(sum(len(item.senders) == 1 for item in kept)),
        arms={arm: mean_metrics([item.metrics[arm] for item in chosen]) for arm in GuardArm},
    )


@step
def summarize_guards(results: tuple[RotationGuards, ...]) -> GuardReport:
    supported = [result for result in results if result.supported]
    conditions = [item for result in supported for item in result.conditions]
    return GuardReport(
        supported_fits=ItemCount(len(supported)),
        faults=tuple(_summary(fault, conditions) for fault in GuardFault),
        results=results,
    )
