import numpy as np
import pytest
from docs.validation.bundle import pack, replay
from docs.validation.consensus import aggregate
from docs.validation.signatures import running
from docs.validation.swaps import match


def test_rank_control_matches_size_despite_ties() -> None:
    np.testing.assert_array_equal(match(np.array([1.0, 2.0, 2.0, 3.0]), 2), [0, 1, 0, 1])


def test_ensemble_clips_after_averaging_and_starts_fresh() -> None:
    data = np.array([[[12.0, -20.0, 4.0], [1.0, 3.0, 1.0]], [[0.0, 0.0, 0.0], [1.0, 3.0, 1.0]]])
    score = aggregate(data, np.array([2, 1]), "capped", 1)
    np.testing.assert_allclose(score, [[2.0, 2 / 3, 1.0], [0.5, 4 / 3, 0.5]])


def test_stream_restarts_without_reading_future_windows() -> None:
    y = running(np.array([3.0, -5.0, 4.0, 6.0]), np.array([2, 2]), 0)
    np.testing.assert_allclose(y, [3.0, -1.0, 4.0, 5.0])


def test_bundle_rejects_trailing_bytes_and_invalid_threshold() -> None:
    with pytest.raises(ValueError, match="Invalid ensemble"):
        pack([b"x"] * 5, float("nan"))
    with pytest.raises(ValueError, match="Invalid payload"):
        replay(pack([b"x"] * 5, 1.0) + b"x", np.zeros((1, 1)), np.array([1]))
