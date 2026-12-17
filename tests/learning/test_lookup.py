import numpy as np

from fedcueguard.learning.lookup import (
    fit_lookup,
    lookup_wire_bytes,
    score_lookup,
)
from fedcueguard.types import Panels


def test_lookup_detector_separates_unseen_positive_patterns_and_counts_wire_bytes() -> None:
    site_a = Panels(
        windows=np.array([[0.0, 2.0], [0.0, 3.0], [1.0, 0.0], [1.0, 0.0]]),
        lengths=np.array([2, 2], dtype=np.int64),
    )
    site_b = Panels(
        windows=np.array([[0.0, 1.0], [2.0, 0.0]]),
        lengths=np.array([1, 1], dtype=np.int64),
    )
    groups = [np.array([1.0, 0.0]), np.array([1.0, 0.0])]
    model = fit_lookup([site_a, site_b], groups)
    scores = score_lookup(
        model,
        np.array([[0.0, 5.0], [3.0, 0.0], [5.0, 5.0]]),
    )
    assert scores[0] > scores[1]
    assert scores[2] == model.fallback

    upload_bytes, detector_bytes = lookup_wire_bytes(model, [site_a, site_b])
    assert upload_bytes > 0
    assert detector_bytes > 16
