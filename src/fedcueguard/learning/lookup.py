import math
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    ByteCount,
    DetectorBytes,
    FloatMatrix,
    FloatVector,
    ItemCount,
    Membership,
    PackFormat,
    Panels,
    ScoreValue,
    Unit,
)


@dataclass(frozen=True, slots=True)
class LookupDetector:
    patterns: Mapping[DetectorBytes, ScoreValue]
    fallback: ScoreValue
    width: ItemCount


def _keys(windows: FloatMatrix) -> list[DetectorBytes]:
    raw = np.packbits(windows > 0, axis=1).tobytes()
    width = -(-len(windows.T) // Unit.BITS_PER_BYTE)
    return [
        DetectorBytes(raw[index * width : (index + 1) * width]) for index in range(len(windows))
    ]


@step
def fit_lookup(panels: Sequence[Panels], groups: Sequence[FloatVector]) -> LookupDetector:
    positive: Counter[DetectorBytes] = Counter()
    negative: Counter[DetectorBytes] = Counter()
    positive_runs = 0
    negative_runs = 0
    for panel, assigned in zip(panels, groups, strict=True):
        keys = _keys(panel.windows)
        starts = np.cumsum(panel.lengths) - panel.lengths
        for run in range(len(panel.lengths)):
            begin = starts.item(run)
            end = begin + panel.lengths.item(run)
            run_keys = set(keys[begin:end])
            if assigned.item(run) > Membership.UNDECIDED:
                positive_runs += 1
                positive.update(run_keys)
            else:
                negative_runs += 1
                negative.update(run_keys)
    smoothing = study_config().compact.smoothing
    p_denom = max(1, positive_runs)
    n_denom = max(1, negative_runs)
    scores = {
        key: ScoreValue(
            math.log((positive[key] / p_denom + smoothing) / (negative[key] / n_denom + smoothing))
        )
        for key in positive.keys() | negative.keys()
    }
    fallback = ScoreValue(0.0)
    return LookupDetector(scores, fallback, ItemCount(len(panels[0].windows.T)))


def score_lookup(model: LookupDetector, windows: FloatMatrix) -> FloatVector:
    return np.array(
        [model.patterns.get(key, model.fallback) for key in _keys(windows)],
        dtype=np.float64,
    )


def lookup_wire_bytes(
    model: LookupDetector, panels: Sequence[Panels]
) -> tuple[ByteCount, ByteCount]:
    packed_key = -(-model.width // Unit.BITS_PER_BYTE)
    word = np.dtype(PackFormat.FOREST_NODE_LEN).itemsize
    unique_by_site = [len(set(_keys(panel.windows))) for panel in panels]
    upload = sum(word + count * (packed_key + 2 * word) for count in unique_by_site)
    header = 2 * Unit.BITS_PER_BYTE
    detector = header + len(model.patterns) * (packed_key + word)
    return ByteCount(upload), ByteCount(detector)
