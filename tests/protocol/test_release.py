import hashlib
import json
import math

import pytest

from fedcueguard.config import study_config
from fedcueguard.protocol.detector import encode_detector
from fedcueguard.protocol.release import (
    ReleaseContext,
    bind_release,
    schema_digest,
    verify_release,
)
from fedcueguard.types import (
    ByteCount,
    Comparison,
    DataIntegrityError,
    DetectorBytes,
    FileDigest,
    ScoreValue,
)
from tests.support.detectors import CALIBRATION, release_context, sample_detector, use_schema


@pytest.fixture(autouse=True)
def seven_columns() -> None:
    use_schema(7)


def _released(threshold: ScoreValue | None, runs: int = 90) -> tuple[DetectorBytes, ReleaseContext]:
    return encode_detector(sample_detector(threshold)), release_context(runs)


def test_the_schema_digest_depends_on_the_names_and_their_order() -> None:
    names = study_config().contract.network_columns
    text = json.dumps(list(names)).encode()
    assert schema_digest(names) == FileDigest(hashlib.sha256(text).hexdigest())
    assert schema_digest(tuple(reversed(names + names))) != schema_digest(names)


def test_a_release_binds_the_model_schema_calibration_rank_and_threshold() -> None:
    data, context = _released(ScoreValue(0.25))
    manifest = bind_release(data, context)
    assert manifest.detector_sha256 == FileDigest(hashlib.sha256(data).hexdigest())
    assert manifest.detector_bytes == ByteCount(len(data))
    assert manifest.schema_sha256 == schema_digest(study_config().contract.network_columns)
    assert manifest.calibration_sha256 == CALIBRATION
    assert manifest.rank == 90
    assert manifest.threshold == 0.25
    assert manifest.comparison is Comparison.STRICTLY_ABOVE
    assert verify_release(manifest, data).threshold == 0.25


def test_too_few_calibration_runs_give_an_explicit_abstention() -> None:
    data, context = _released(None, runs=3)
    manifest = bind_release(data, context)
    assert manifest.rank is None
    assert manifest.tail_bound is None
    assert manifest.threshold is None
    assert verify_release(manifest, data).threshold is None


def test_a_threshold_without_a_rank_or_a_rank_without_a_threshold_cannot_be_bound() -> None:
    high_threshold, low_runs = _released(ScoreValue(0.25), runs=3)
    with pytest.raises(DataIntegrityError):
        bind_release(high_threshold, low_runs)
    missing_threshold, enough_runs = _released(None, runs=90)
    with pytest.raises(DataIntegrityError):
        bind_release(missing_threshold, enough_runs)


def test_a_changed_model_is_refused_even_with_the_original_threshold() -> None:
    data, context = _released(ScoreValue(0.25))
    manifest = bind_release(data, context)
    other = encode_detector(sample_detector(ScoreValue(0.25), width=5))
    with pytest.raises(DataIntegrityError):
        verify_release(manifest, other)
    flipped = DetectorBytes(data[:-1] + bytes([data[-1] ^ 1]))
    with pytest.raises(DataIntegrityError):
        verify_release(manifest, flipped)


def test_a_manifest_for_another_schema_is_refused() -> None:
    data, context = _released(ScoreValue(0.25))
    manifest = bind_release(data, context)
    forged = manifest.model_copy(update={"schema_sha256": CALIBRATION})
    with pytest.raises(DataIntegrityError):
        verify_release(forged, data)


def test_a_manifest_whose_threshold_differs_from_the_model_is_refused() -> None:
    data, context = _released(ScoreValue(0.25))
    manifest = bind_release(data, context)
    forged = manifest.model_copy(update={"threshold": ScoreValue(0.5)})
    with pytest.raises(DataIntegrityError):
        verify_release(forged, data)


def test_changed_layout_metadata_is_rejected_even_for_the_same_binary() -> None:
    data, context = _released(ScoreValue(0.25))
    manifest = bind_release(data, context)
    revised = manifest.model_copy(update={"layout": context.layout + 1})
    with pytest.raises(DataIntegrityError, match="binding"):
        verify_release(revised, data)


def test_release_rejects_a_different_training_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    data, context = _released(ScoreValue(0.25))
    manifest = bind_release(data, context)
    study = study_config()
    changed = study.compact.model_copy(update={"smoothing": 0.01})
    alternate = study.model_copy(update={"compact": changed})
    monkeypatch.setattr("fedcueguard.protocol.release.study_config", lambda: alternate)
    with pytest.raises(DataIntegrityError, match="binding"):
        verify_release(manifest, data)


def test_release_binds_and_checks_the_effective_finite_sample_tail_bound() -> None:
    data, context = _released(ScoreValue(0.25), runs=90)
    manifest = bind_release(data, context)
    assert manifest.tail_bound == pytest.approx(1 - math.pow(0.05, 1 / 90))
    forged = manifest.model_copy(update={"tail_bound": 0.01})
    with pytest.raises(DataIntegrityError, match="tail"):
        verify_release(forged, data)


def test_release_verification_allows_tiny_float_drift_and_refuses_none_mismatch() -> None:
    data, context = _released(ScoreValue(0.25), runs=90)
    manifest = bind_release(data, context)
    assert manifest.threshold is not None
    assert manifest.tail_bound is not None
    nudged = manifest.model_copy(
        update={
            "threshold": ScoreValue(manifest.threshold + 1e-12),
            "tail_bound": manifest.tail_bound + 1e-12,
        }
    )
    assert verify_release(nudged, data).threshold == pytest.approx(0.25)
    dropped = manifest.model_copy(update={"threshold": None})
    with pytest.raises(DataIntegrityError, match="threshold"):
        verify_release(dropped, data)


def test_strict_release_binds_the_actual_order_statistic() -> None:
    data, context = _released(ScoreValue(0.25), runs=100)
    manifest = bind_release(data, context)
    assert manifest.rank == 99
    assert manifest.tail_bound == pytest.approx(0.04655981145)
    assert manifest.operating_point.name == "POPULATION_TAIL"
    low_data, low_context = _released(ScoreValue(0.25), runs=58)
    with pytest.raises(DataIntegrityError):
        bind_release(low_data, low_context)
