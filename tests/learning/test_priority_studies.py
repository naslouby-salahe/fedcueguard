import numpy as np
import pytest
from docs.validation.bursts import describe
from docs.validation.feng_shift import history
from docs.validation.long_replay import PairedFilter, StrengthFilter, splice, summarize
from docs.validation.proxy_guard import gate
from docs.validation.weight_study import weighted

from fedcueguard.learning.residual import residual_masses


def test_rolling_history_respects_time_and_capture_breaks() -> None:
    times = np.array([5, 2, 1, 6, 7])
    x = times[:, None].astype(float)
    np.testing.assert_allclose(history(x, times, 2).ravel(), [5, 1.5, 1, 5.5, 6.5])


def test_packet_summary_is_invariant_to_renaming_and_order() -> None:
    a = [(1.0, 60, "a", "b", "4000", "80"), (1.007, 80, "b", "a", "80", "4000")]
    b = [(1.007, 80, "d", "c", "80", "4000"), (1.0, 60, "c", "d", "4000", "80")]
    assert describe(a) == describe(b)
    assert describe(a)[13] == 2
    assert len(describe([])) == len(describe(a))


def test_guard_uses_source_information_and_floor() -> None:
    groups = np.array([1.0, 0.0, 1.0, 0.0])
    p = np.array([0.8, 0.15, 0.97, 0.11])
    w, ess = weighted(groups, p, 0.1, 2)
    assert 0 < ess <= 1
    np.testing.assert_allclose(w.positive, residual_masses(groups, p).positive)
    np.testing.assert_allclose(gate(groups, p).negative, w.negative)
    np.testing.assert_array_equal(gate(groups, 1 - p).positive, groups)
    sparse = np.concatenate((np.ones(1), np.zeros(10)))
    np.testing.assert_array_equal(gate(sparse, sparse).positive, sparse)


def test_replay_preserves_background_and_counts_starts_only() -> None:
    n = np.arange(1550, dtype=float)
    p = -np.arange(100, dtype=float) - 1
    x, pos = splice(n, p, 16)
    np.testing.assert_array_equal(x[x >= 0], n)
    assert np.unique(x[pos]).size == 48
    flags = x < 0
    flags[pos[0, 0] - 1] = True
    row = summarize(flags, pos, np.ones(3, dtype=bool))
    assert row["hits"] == 2
    assert row["lost"] == 1
    latencies = row["latencies"]
    assert isinstance(latencies, list)
    assert latencies[1] == 2
    assert row["suffix"] == 0


@pytest.mark.parametrize("detector", [PairedFilter(0.5, 2), StrengthFilter(0.5, -2)])
def test_pair_confirmation_across_chunks(detector: PairedFilter) -> None:
    assert not detector.step(3.6)
    with pytest.raises(ValueError, match="Nonfinite"):
        detector.step(float("nan"))
    assert detector.update(np.array([3.6]))[0]
    assert not PairedFilter(0.5).step(3.5)
