from collections.abc import Iterator

import numpy as np
from numpy.typing import NDArray

class StratifiedKFold:
    def __init__(
        self,
        *,
        n_splits: int = 5,
        shuffle: bool = False,
        random_state: int | None = None,
    ) -> None: ...
    def split(
        self, x: NDArray[np.float64], y: NDArray[np.int64]
    ) -> Iterator[tuple[NDArray[np.intp], NDArray[np.intp]]]: ...
