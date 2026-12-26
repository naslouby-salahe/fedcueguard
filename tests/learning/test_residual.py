import struct

import numpy as np
import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.learning.adaptive_ferns import EpisodeMasses
from fedcueguard.learning.ferns import histogram, run_cells
from fedcueguard.learning.residual import (
    crossfit_traffic_probability,
    guarded_masses,
    pool_weighted_summaries,
    prefix_running_mean,
    residual_masses,
    weighted_exposure_histogram,
)
from fedcueguard.protocol.detector import encode_upload
from fedcueguard.protocol.weighted import encode_weighted, pool_uploads
from fedcueguard.types import (
    DataIntegrityError,
    ItemCount,
    Panels,
    ProtocolError,
    ScoreValue,
    Seed,
    Switch,
    UploadBytes,
)
from tests.support.tables import write_signed_tables


def test_crossfit_traffic_probability_returns_constant_prior_for_small_class() -> None:
    windows = np.ones((6, 2), dtype=np.float64)
    panel = Panels(windows=windows, lengths=np.array([1, 1, 1, 1, 1, 1], dtype=np.int64))
    groups = np.array([1.0, 1.0, 0.0, 0.0, 0.0, 0.0], dtype=np.float64)
    probs = crossfit_traffic_probability(panel, groups, Seed(41))
    np.testing.assert_allclose(probs, np.full(6, 2.0 / 6.0))


def test_crossfit_traffic_probability_separates_clean_traffic_groups() -> None:
    rng = np.random.default_rng(7)
    neg = rng.normal(-2.0, 0.2, size=(12, 3))
    pos = rng.normal(2.0, 0.2, size=(12, 3))
    windows = np.vstack((neg, pos))
    panel = Panels(windows=windows, lengths=np.ones(24, dtype=np.int64))
    groups = np.concatenate((np.zeros(12), np.ones(12)))
    probs = crossfit_traffic_probability(panel, groups, Seed(42))
    assert probs.shape == (24,)
    assert float(probs[12:].mean()) > float(probs[:12].mean()) + 0.5


def test_residual_masses_emphasize_cross_modal_disagreements() -> None:
    groups = np.array([1.0, 1.0, 0.0, 0.0], dtype=np.float64)
    traffic_prob = np.array([0.05, 0.95, 0.95, 0.05], dtype=np.float64)
    masses = residual_masses(groups, traffic_prob)
    assert masses.positive[0] > 5.0 * masses.positive[1]
    assert masses.positive[2] == 0.0
    assert masses.negative[2] > 5.0 * masses.negative[3]
    assert masses.negative[0] == 0.0


def test_weighted_exposure_histogram_matches_uniform_histogram_when_binary() -> None:
    codes = np.array([[0], [1], [1], [0], [1], [0]], dtype=np.int64)
    coverage = run_cells(codes, np.array([3, 2, 1], dtype=np.int64))
    groups = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    expected = histogram(coverage, groups)
    got = weighted_exposure_histogram(coverage, EpisodeMasses(groups, 1.0 - groups))
    np.testing.assert_allclose(got, expected)


def test_pool_weighted_summaries_weights_positive_and_negative_rows_independently() -> None:
    first = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float64)
    second = np.array([[0.0, 1.0], [1.0, 0.0]], dtype=np.float64)
    pooled = pool_weighted_summaries(
        [first, second],
        [ScoreValue(3.0), ScoreValue(1.0)],
        [ScoreValue(1.0), ScoreValue(3.0)],
    )
    np.testing.assert_allclose(pooled, [[0.75, 0.25], [0.75, 0.25]])
    with pytest.raises(DataIntegrityError):
        pool_weighted_summaries([], [], [])
    with pytest.raises(DataIntegrityError):
        pool_weighted_summaries([first], [ScoreValue(1.0), ScoreValue(2.0)], [ScoreValue(1.0)])


def test_prefix_running_mean_resets_at_episode_boundaries_and_validates_inputs() -> None:
    scores = np.array([2.0, 4.0, 10.0, 2.0], dtype=np.float64)
    lengths = np.array([2, 2], dtype=np.int64)
    np.testing.assert_allclose(
        prefix_running_mean(scores, lengths, ItemCount(0)), [2.0, 3.0, 10.0, 6.0]
    )
    np.testing.assert_allclose(
        prefix_running_mean(scores, lengths, ItemCount(2)),
        [2.0 / 3.0, 6.0 / 4.0, 10.0 / 3.0, 12.0 / 4.0],
    )
    with pytest.raises(DataIntegrityError):
        prefix_running_mean(scores, np.array([2, 1], dtype=np.int64), ItemCount(0))


def test_residual_cli_command_runs_on_synthetic_workspace(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    result = CliRunner().invoke(app, ["residual"])
    assert result.exit_code == 0, result.output


def test_weighted_exchange_includes_both_masses_and_rejects_damage() -> None:

    cov = run_cells(np.array([[0], [1], [1]], dtype=np.int64), np.ones(3, dtype=np.int64))
    masses = EpisodeMasses(np.array([0.2, 0.4, 0.0]), np.array([0.0, 0.0, 0.3]))
    packet = encode_weighted(cov, masses)
    hist = weighted_exposure_histogram(cov, masses)
    assert len(packet) == 16 + len(encode_upload(hist))
    pooled = pool_uploads([packet], ItemCount(cov.cells), Switch(1))
    assert pooled.size == len(packet)
    np.testing.assert_array_equal(pooled.summary, hist.astype(np.float32).astype(np.float64))
    for damaged in [packet[:8], packet[:-1], struct.pack("<dd", np.nan, 1) + packet[16:]]:
        with pytest.raises(ProtocolError):
            pool_uploads([UploadBytes(damaged)], ItemCount(cov.cells), Switch(1))
    with pytest.raises(ProtocolError):
        pool_uploads([], ItemCount(cov.cells), Switch(1))


def test_guard_requires_strict_majority_and_no_reversal() -> None:
    g = np.array([0.0, 0.0, 1.0, 1.0])
    strong = (g, g)
    weak = (g, np.array([0.25, 0.25, 0.75, 0.75]))
    reversed_pair = (g, 1 - g)
    weighted = guarded_masses([strong, weak, strong])
    np.testing.assert_array_equal(weighted[1].positive, residual_masses(*weak).positive)
    for group in ([strong, weak], [strong, strong, reversed_pair], [strong, strong, (g, g * 0)]):
        fallback = guarded_masses(group)
        np.testing.assert_array_equal(fallback[0].positive, g)
        np.testing.assert_array_equal(fallback[0].negative, 1 - g)
    with pytest.raises(DataIntegrityError):
        _ = guarded_masses([])


def test_guard_vetoes_constant_prior_even_when_rounding_creates_a_positive_gap() -> None:
    g = np.array([0.0, 0.0, 1.0, 1.0])
    scarce = (np.arange(11) < 3).astype(np.float64)
    prior = np.full(11, 3 / 11, dtype=np.float64)
    result = guarded_masses([(g, g), (scarce, prior), (g, g)])
    np.testing.assert_array_equal(result[0].positive, g)
    np.testing.assert_array_equal(result[1].negative, 1 - scarce)


def test_sparse_fallback_caps_only_positive_source_mass() -> None:
    small = (np.arange(12) < 3).astype(np.float64)
    large = (np.arange(12) < 9).astype(np.float64)
    empty = np.zeros_like(small)
    result = guarded_masses([(small, small * 0), (large, large), (empty, empty)])
    np.testing.assert_array_equal(result[0].positive, small)
    np.testing.assert_allclose(result[1].positive, large * 4 / 9)
    np.testing.assert_array_equal(result[1].negative, 1 - large)
    np.testing.assert_array_equal(result[2].positive, empty)
    ordinary = guarded_masses([(large, 1 - large), (large, large)])
    np.testing.assert_array_equal(ordinary[0].positive, large)


def test_minority_only_sources_keep_count_pooling_when_support_is_sparse() -> None:
    small = (np.arange(16) < 4).astype(np.float64)
    medium = (np.arange(16) < 8).astype(np.float64)
    prior = np.full(16, 0.25, dtype=np.float64)
    masses = guarded_masses([(small, prior), (medium, medium)])
    np.testing.assert_array_equal(masses[1].positive, medium)
    major = 1 - small
    capped = guarded_masses([(small, prior), (major, major)])
    np.testing.assert_allclose(capped[1].positive.sum(), 4)
