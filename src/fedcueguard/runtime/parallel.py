from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor

from fedcueguard.config import runtime_settings
from fedcueguard.runtime.logs import stage, tracked
from fedcueguard.types import ItemCount, OperationName


@stage
def in_parallel[Item, Result](
    operation: Callable[[Item], Result], items: Sequence[Item], label: OperationName
) -> tuple[Result, ...]:
    with ThreadPoolExecutor(max_workers=runtime_settings().workers) as pool:
        results = pool.map(operation, items)
        return tuple(tracked(results, ItemCount(len(items)), label))
