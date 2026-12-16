import os
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor

from fedcueguard.runtime.logs import stage, tracked
from fedcueguard.types import ComputeProfile, ItemCount, OperationName, WorkerCount


def _workers(compute: ComputeProfile) -> WorkerCount:
    available = len(os.sched_getaffinity(0))
    return WorkerCount(1 if compute is ComputeProfile.LIGHT else available)


@stage
def in_parallel[Item, Result](
    operation: Callable[[Item], Result],
    items: Sequence[Item],
    compute: ComputeProfile,
    label: OperationName,
) -> tuple[Result, ...]:
    with ThreadPoolExecutor(max_workers=_workers(compute)) as pool:
        results = pool.map(operation, items)
        return tuple(tracked(results, ItemCount(len(items)), label))
