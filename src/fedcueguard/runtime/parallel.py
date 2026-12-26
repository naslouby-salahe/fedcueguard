from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor

from threadpoolctl import threadpool_limits

from fedcueguard.config import runtime_settings
from fedcueguard.runtime.logs import stage, tracked
from fedcueguard.types import ItemCount, OperationName


@stage
def in_parallel[Item, Result](
    operation: Callable[[Item], Result], items: Sequence[Item], label: OperationName
) -> tuple[Result, ...]:
    with (
        threadpool_limits(limits=1),
        ThreadPoolExecutor(max_workers=runtime_settings().workers) as pool,
    ):
        results = pool.map(operation, items)
        return tuple(tracked(results, ItemCount(len(items)), label))
