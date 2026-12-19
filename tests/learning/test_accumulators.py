import numpy as np
import pytest

from fedcueguard.learning.stream_calibration import (
    AccumulatorSpec,
    ScoredRuns,
    default_accumulator_spec,
    resettable_stream_scores,
    restart_aware_threshold,
    step_accumulator,
    zero_accumulator_state,
)
from fedcueguard.types import DataIntegrityError, EvidenceHorizon, HorizonLimit, ScoreValue, Share


def test_resettable_accumulator_recovers_fast_after_long_benign_prefix() -> None:
    spec = default_accumulator_spec()
    benign = np.full(256, -2.0, dtype=np.float64)
    attack = np.full(16, 3.5, dtype=np.float64)
    stream = np.concatenate((benign, attack))
    scores = resettable_stream_scores(stream, spec, None)
    assert scores.item(-1) > 0.8
    assert scores.item(255) < 0.0


def test_resettable_accumulator_recovers_back_to_benign_after_attack_ends() -> None:
    spec = default_accumulator_spec()
    stream = np.concatenate(
        (np.full(64, 3.0, dtype=np.float64), np.full(64, -2.0, dtype=np.float64))
    )
    scores = resettable_stream_scores(stream, spec, None)
    assert scores.item(63) > 1.5
    assert scores.item(-1) < -0.5


def test_resettable_accumulator_resets_cleanly_on_episode_boundaries() -> None:
    spec = default_accumulator_spec()
    first = np.array([3.0, 3.0, 3.0, 3.0], dtype=np.float64)
    second = np.array([-1.0, -1.0], dtype=np.float64)
    joined = resettable_stream_scores(
        np.concatenate((first, second)),
        spec,
        np.array([4, 2], dtype=np.int64),
    )
    alone = resettable_stream_scores(second, spec, None)
    np.testing.assert_allclose(joined[4:], alone)


def test_resettable_accumulator_caps_horizon_and_validates_inputs() -> None:
    base = default_accumulator_spec()
    spec = AccumulatorSpec(
        k_slow=EvidenceHorizon(4.0),
        alpha_fast=base.alpha_fast,
        reset_up=base.reset_up,
        reset_down=base.reset_down,
        floor_fast=base.floor_fast,
        horizon_cap=HorizonLimit(16.0),
        reset_seed_steps=base.reset_seed_steps,
        fast_penalty=base.fast_penalty,
    )
    state = zero_accumulator_state()
    for _ in range(40):
        state, _ = step_accumulator(state, ScoreValue(1.0), spec)
    assert state.slow_count == 16.0
    bad = AccumulatorSpec(
        k_slow=base.k_slow,
        alpha_fast=Share(0.0),
        reset_up=base.reset_up,
        reset_down=base.reset_down,
        floor_fast=base.floor_fast,
        horizon_cap=base.horizon_cap,
        reset_seed_steps=base.reset_seed_steps,
        fast_penalty=base.fast_penalty,
    )
    with pytest.raises(DataIntegrityError):
        resettable_stream_scores(np.ones(4), bad, None)
    with pytest.raises(DataIntegrityError):
        resettable_stream_scores(np.ones(4), base, np.array([3], dtype=np.int64))


def test_restart_aware_cut_covers_cold_start_without_using_attack_labels() -> None:
    spec = default_accumulator_spec()
    scores = np.full(100 * 64, -2.0, dtype=np.float64)
    lengths = np.full(100, 64, dtype=np.int64)
    cutoff = restart_aware_threshold(ScoredRuns(scores, lengths), spec)
    cold = resettable_stream_scores(scores, spec, lengths)
    assert cutoff == cold.max()
    assert restart_aware_threshold(ScoredRuns(scores[:64], lengths[:1]), spec) is None
    assert restart_aware_threshold(ScoredRuns(scores[:0], lengths[:0]), spec) is None
    with pytest.raises(DataIntegrityError):
        restart_aware_threshold(ScoredRuns(scores, lengths[:0]), spec)
