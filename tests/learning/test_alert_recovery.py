import numpy as np
import pytest
from docs.validation.rearm import RecoveryFilter
from docs.validation.recovery import starts


def test_recovery_uses_only_observed_values_and_preserves_chunk_state() -> None:
    raw = np.full(292, -2.0, dtype=np.float64)
    raw[256:272] = 3.0
    raw[276:] = 3.0
    detector = RecoveryFilter(0.3)
    pieces = [detector.update(raw[i : i + 13]) for i in range(0, len(raw), 13)]
    alerts = np.concatenate(pieces)
    np.testing.assert_array_equal(alerts, RecoveryFilter(0.3).update(raw))
    onset = starts(alerts)
    assert onset[256:272].any()
    assert not alerts[274:276].any()
    assert onset[276:].any()


def test_fast_alert_operates_before_clipping_and_does_not_extend_slow_state() -> None:
    first = RecoveryFilter(0.4)
    second = RecoveryFilter(0.4, fast=4.5)
    assert not first.step(4.6)
    assert second.step(4.6)
    assert first.state == second.state
    assert not second.step(-2.0)
    assert not RecoveryFilter(0.4, fast=4.5).step(4.5)


def test_recovery_rejects_bad_settings_and_nonfinite_input() -> None:
    with pytest.raises(ValueError, match="settings"):
        RecoveryFilter(0.3, 0)
    stream = RecoveryFilter(0.3)
    prior = stream.state
    with pytest.raises(ValueError, match="Nonfinite"):
        stream.step(float("nan"))
    assert stream.state == prior
