import numpy as np
from docs.validation.context import prefix
from docs.validation.followup import replay
from docs.validation.history import running
from docs.validation.robust import cuts
from docs.validation.scorecard import rate
from docs.validation.sequence import changes
from docs.validation.shift import evaluate, rolling
from docs.validation.stability import pending

from fedcueguard.types import Panels


def test_running_state_restarts_and_never_reads_later_windows() -> None:
    lengths = np.array([2, 3])
    values = np.array([1.0, 3.0, 8.0, 4.0, 2.0])
    np.testing.assert_allclose(prefix(values, lengths), [1.0, 2.0, 8.0, 6.0, 14 / 3])
    first = running(Panels(values[:, None], lengths)).windows
    values[[1, 4]] = 999
    other = running(Panels(values[:, None], lengths)).windows
    np.testing.assert_array_equal(first[[0, 2, 3]], other[[0, 2, 3]])
    np.testing.assert_allclose(first[2:3], [[np.log(9.0), 0.0]])


def test_feedback_only_uses_past_verified_benign_scores() -> None:
    benign = np.array([False, True, True, False])
    peaks = np.array([1000.0, 101.0, 102.0, 0.0])
    np.testing.assert_array_equal(rolling(np.arange(100.0), peaks, benign), [98, 98, 99, 101])


def test_calibration_uses_strict_exceedance_and_equal_episode_weight() -> None:
    lengths = np.array([1, 2, 1] + [1] * 160)
    scores = np.array([1.0, 2.0, 1.0, 2.0] + [1.0] * 100 + [2.0] * 60)
    metrics = evaluate(scores, lengths, np.array([True, False, False]), 100)
    assert metrics["local"]["fpr"] == 0
    assert metrics["local"]["coverage"] == 0.75
    assert metrics["combined"]["coverage"] == 0


def test_archived_transfer_matches_every_supported_baseline() -> None:
    assert replay() == 600


def test_delayed_policy_withholds_twenty_five_completed_episodes() -> None:
    benign = np.array([True, True] + [False] * 26)
    scores = np.concatenate(([110.0, 120.0], np.full(26, 105.0), np.arange(100.0), np.zeros(60)))
    metrics = evaluate(scores, np.ones(len(scores), dtype=int), benign, 100)
    assert metrics["verified"]["coverage"] == 0
    assert metrics["delayed"]["coverage"] == 25 / 26


def test_delayed_maximum_cannot_see_unverified_peaks() -> None:
    cal = np.arange(100.0)
    peaks = np.array([900.0, 110.0, 120.0, 130.0, 140.0])
    benign = np.array([False, True, True, True, True])
    np.testing.assert_array_equal(cuts(cal, peaks, benign, 2), [99, 99, 99, 99, 110])


def test_pending_only_uses_completed_windows() -> None:
    peaks = np.arange(1.0, 8.0)
    base = np.zeros(7)
    benign = np.ones(7, bool)
    np.testing.assert_array_equal(pending(base, peaks, benign, 3), [0, 0, 0, 3, 4, 5, 6])


def test_traffic_deltas_reset_at_each_boundary() -> None:
    panel = Panels(np.array([[1.0], [2.0], [7.0], [8.0]]), np.array([2, 2]))
    np.testing.assert_allclose(
        changes(panel).windows[:, 1:2], [[0.0], [np.log(1.5)], [0.0], [np.log(9 / 8)]]
    )


def test_scorecard_requires_coverage_and_false_alerts() -> None:
    assert rate(80, 5, 5) == "Strong"
    assert rate(95, 1, 6) == "Weak"
    assert rate(79, 0, None) == "Weak"
    assert rate(99, None, None) == "Unrated"
