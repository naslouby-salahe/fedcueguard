"""Offline replay of a five-detector prefix ensemble using network windows alone."""

import struct

import numpy as np

from fedcueguard.protocol.detector import decode_detector, detector_scores
from fedcueguard.types import DetectorBytes

HEADER = struct.Struct("<4sd5I")
MAGIC = b"FCG1"
COUNT = 5


def pack(parts: list[bytes], threshold: float) -> bytes:
    if len(parts) != COUNT or not np.isfinite(threshold):
        raise ValueError("Invalid ensemble")
    return HEADER.pack(MAGIC, threshold, *map(len, parts)) + b"".join(parts)


def replay(payload: bytes, x: np.ndarray, lens: np.ndarray) -> np.ndarray:
    if len(payload) < HEADER.size:
        raise ValueError("Missing header")
    tag, threshold, *sizes = HEADER.unpack_from(payload)
    if (
        tag != MAGIC
        or not np.isfinite(threshold)
        or min(sizes) <= 0
        or sum(sizes) + HEADER.size != len(payload)
    ):
        raise ValueError("Invalid payload")
    if sum(lens) != len(x) or np.any(lens <= 0):
        raise ValueError("Invalid episode boundaries")
    offset = HEADER.size
    scores = np.zeros(len(x))
    for size in sizes:
        model = decode_detector(DetectorBytes(payload[offset : offset + size]))
        scores += detector_scores(model, x)
        offset += size
    scores /= COUNT
    alerts = np.zeros(len(x), dtype=bool)
    i = 0
    for length in lens:
        total = 0.0
        for t in range(1, length + 1):
            total += scores[i]
            alerts[i] = total / t > threshold
            i += 1
    return alerts
