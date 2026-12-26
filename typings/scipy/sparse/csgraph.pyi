import numpy as np
from numpy.typing import NDArray

from . import csr_array

def connected_components(
    graph: csr_array, *, directed: bool, connection: str
) -> tuple[int, NDArray[np.int32]]: ...
