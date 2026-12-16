import numpy as np

from fedcueguard.config import study_config
from fedcueguard.core.cue import standardize
from fedcueguard.runtime.logs import step
from fedcueguard.types import FloatMatrix, FloatVector, IntVector


@step
def fixed_point_moment(cue: FloatVector, hosts: FloatMatrix) -> IntVector:
    bits = study_config().teacher.fraction_bits
    unit = standardize(standardize(cue))
    moment = hosts.T @ unit / max(unit.size, 1)
    limit = 1 << (bits - 1)
    scaled = np.rint(moment * (1 << bits))
    return np.clip(scaled, -limit, limit - 1).astype(np.int64)
