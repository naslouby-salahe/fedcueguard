import math
import struct

import numpy as np
import pytest

from fedcueguard.config import study_config
from fedcueguard.learning.adaptive_ferns import AdaptiveTest
from fedcueguard.learning.ferns import cyclic_layout, quantize
from fedcueguard.protocol.detector import (
    AdaptiveDetector,
    Detector,
    adaptive_detector_scores,
    aggregate_uploads,
    decode_adaptive_detector,
    decode_detector,
    decode_upload,
    detector_scores,
    encode_adaptive_detector,
    encode_detector,
    encode_upload,
)
from fedcueguard.types import (
    ColumnIndex,
    CycleCount,
    DetectorBytes,
    FloatMatrix,
    ItemCount,
    ProtocolError,
    Repetition,
    ScoreValue,
    Seed,
    ThresholdValue,
    UploadBytes,
    UploadPrecision,
)
from tests.support.detectors import sample_detector, use_schema


@pytest.fixture(autouse=True)
def seven_columns() -> None:
    use_schema(7)


def _summary() -> FloatMatrix:
    generator = np.random.default_rng(3)
    summary = generator.random((2, 128))
    summary[generator.random((2, 128)) < 0.6] = 0
    return summary


def test_an_upload_keeps_only_nonzero_values_in_single_precision() -> None:
    summary = _summary()
    upload = encode_upload(summary)
    nonzero = np.count_nonzero(summary)
    assert len(upload) == -(-summary.size // 8) + 4 * nonzero
    np.testing.assert_array_equal(
        decode_upload(upload, ItemCount(len(summary.T))),
        summary.astype(np.float32).astype(np.float64),
    )


@pytest.mark.parametrize(("cut", "extra"), [(1, b""), (0, b"\x00")])
def test_an_upload_of_the_wrong_length_is_refused(cut: int, extra: bytes) -> None:
    summary = _summary()
    data = encode_upload(summary)
    with pytest.raises(ProtocolError):
        decode_upload(UploadBytes(data[: len(data) - cut] + extra), ItemCount(len(summary.T)))


def test_uploads_are_averaged_after_the_single_precision_round_trip() -> None:
    first, second = _summary(), _summary() * 0.5
    expected = np.mean([first, second], axis=0).astype(np.float32)
    got = aggregate_uploads([encode_upload(first), encode_upload(second)], ItemCount(len(first.T)))
    np.testing.assert_allclose(got, expected, rtol=1e-6)


def _assert_detector_payload(
    decoded: Detector | AdaptiveDetector,
    expected: Detector | AdaptiveDetector,
    scores_decoded: np.ndarray,
    scores_expected: np.ndarray,
) -> None:
    np.testing.assert_array_equal(decoded.layout, expected.layout)
    np.testing.assert_array_equal(decoded.levels.codes, expected.levels.codes)
    assert decoded.levels.scale == expected.levels.scale
    assert decoded.threshold == expected.threshold
    np.testing.assert_array_equal(scores_decoded, scores_expected)


def test_a_detector_round_trips_with_its_exact_size_and_scores() -> None:
    detector = sample_detector(ScoreValue(0.25))
    data = encode_detector(detector)
    groups = len(detector.layout.T)
    kept = np.count_nonzero(detector.levels.codes)
    header = struct.calcsize("<Hd")
    assert len(data) == header + groups + 4 + groups * 64 // 8 + kept
    decoded = decode_detector(data)
    windows = np.random.default_rng(6).normal(size=(50, 7))
    _assert_detector_payload(
        decoded, detector, detector_scores(decoded, windows), detector_scores(detector, windows)
    )


def test_an_uncalibrated_detector_keeps_an_infinite_threshold_and_abstains() -> None:
    data = encode_detector(sample_detector(None))
    assert struct.unpack_from("<Hd", data)[1] == math.inf
    assert decode_detector(data).threshold is None


@pytest.mark.parametrize("cut", [0, 5, 20, -1])
def test_a_truncated_detector_is_refused(cut: int) -> None:
    data = encode_detector(sample_detector(ScoreValue(0.25)))
    with pytest.raises(ProtocolError):
        decode_detector(DetectorBytes(data[:cut]))


def test_a_detector_with_surplus_bytes_or_a_wrong_group_count_is_refused() -> None:
    data = encode_detector(sample_detector(ScoreValue(0.25)))
    with pytest.raises(ProtocolError):
        decode_detector(DetectorBytes(data + b"\x00"))
    groups = struct.unpack_from("<Hd", data)[0]
    bad = struct.pack("<Hd", groups + 1, 0.0) + data[struct.calcsize("<Hd") :]
    with pytest.raises(ProtocolError):
        decode_detector(DetectorBytes(bad))


def test_a_layout_with_a_column_beyond_one_byte_cannot_be_encoded() -> None:
    layout = cyclic_layout(np.array([300, 301, 302]), Seed(41), Repetition(5))
    levels = quantize(np.ones(len(layout.T) * 64))
    with pytest.raises(ProtocolError):
        encode_detector(Detector(layout, levels, None))


@pytest.mark.parametrize("bad", [np.nan, np.inf, -0.1, 1.01])
def test_invalid_site_frequencies_are_rejected_before_pooling(bad: float) -> None:
    bitmap = np.packbits(np.array([True, True])).tobytes()
    forged = UploadBytes(bitmap + np.asarray([bad, 0.5], dtype=np.float32).tobytes())
    with pytest.raises(ProtocolError):
        decode_upload(forged, ItemCount(1))


def test_mismatched_cycles_cannot_silently_change_the_reconstructed_layout() -> None:
    detector = sample_detector(None)
    data = bytearray(encode_detector(detector))
    first = struct.calcsize("<Hd")
    data[first] = data[first + 1]
    with pytest.raises(ProtocolError):
        decode_detector(DetectorBytes(bytes(data)))


def test_a_layout_with_a_column_outside_the_network_schema_is_refused() -> None:
    limit = len(study_config().contract.network_columns)
    layout = cyclic_layout(np.arange(limit, limit + 7), Seed(41), Repetition(5))
    levels = quantize(np.ones(len(layout.T) * 64))
    data = encode_detector(Detector(layout, levels, None))
    with pytest.raises(ProtocolError):
        decode_detector(data)


@pytest.mark.parametrize(
    ("precision", "width", "max_level"),
    [(UploadPrecision.UINT16, 2, 65535), (UploadPrecision.UINT8, 1, 255)],
)
def test_quantized_uploads_round_trip_within_quantization_step_and_omit_zeros(
    monkeypatch: pytest.MonkeyPatch,
    precision: UploadPrecision,
    width: int,
    max_level: int,
) -> None:
    rules = study_config()
    changed = rules.compact.model_copy(update={"upload_precision": precision})
    monkeypatch.setattr(
        "fedcueguard.protocol.detector.study_config",
        lambda: rules.model_copy(update={"compact": changed}),
    )
    summary = _summary()
    summary[0, 0] = 1e-6
    upload = encode_upload(summary)
    quantized = np.rint(np.clip(summary, 0, 1) * max_level)
    nonzero = np.count_nonzero(quantized)
    assert len(upload) == -(-summary.size // 8) + width * nonzero
    decoded = decode_upload(upload, ItemCount(len(summary.T)))
    np.testing.assert_allclose(decoded, quantized / max_level, atol=1e-12)
    assert decoded[0, 0] == 0.0
    truncated = UploadBytes(upload[:-1])
    with pytest.raises(ProtocolError):
        decode_upload(truncated, ItemCount(len(summary.T)))


@pytest.mark.parametrize(
    "precision", [UploadPrecision.FLOAT32, UploadPrecision.UINT16, UploadPrecision.UINT8]
)
@pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf, -0.1, 1.01])
def test_encode_upload_rejects_nonfinite_or_out_of_range_frequencies(
    monkeypatch: pytest.MonkeyPatch, precision: UploadPrecision, bad: float
) -> None:
    rules = study_config()
    changed = rules.compact.model_copy(update={"upload_precision": precision})
    monkeypatch.setattr(
        "fedcueguard.protocol.detector.study_config",
        lambda: rules.model_copy(update={"compact": changed}),
    )
    summary = np.array([[bad], [0.5]], dtype=np.float64)
    with pytest.raises(ProtocolError):
        encode_upload(summary)


@pytest.mark.parametrize("code", [0, -128])
def test_marked_detector_levels_reject_zero_and_out_of_range_codes(code: int) -> None:
    detector = sample_detector(ScoreValue(0.25))
    raw = bytearray(encode_detector(detector))
    raw[-1] = np.int8(code).tobytes()[0]
    corrupted = DetectorBytes(bytes(raw))
    with pytest.raises(ProtocolError):
        decode_detector(corrupted)


def test_an_adaptive_detector_round_trips_thresholds_and_scores_identically() -> None:
    tests = tuple(AdaptiveTest(ColumnIndex(i), ThresholdValue(0.25 * i)) for i in range(7))
    layout = cyclic_layout(np.arange(7, dtype=np.int64), Seed(41), Repetition(5))
    levels = quantize(np.random.default_rng(14).normal(size=len(layout.T) * 64))
    detector = AdaptiveDetector(tests, layout, levels, ScoreValue(0.15))
    data = encode_adaptive_detector(detector, CycleCount(3))
    decoded = decode_adaptive_detector(data)
    assert decoded.tests == detector.tests
    assert decoded.tests == detector.tests
    windows = np.random.default_rng(15).normal(size=(40, 7))
    _assert_detector_payload(
        decoded,
        detector,
        adaptive_detector_scores(decoded, windows),
        adaptive_detector_scores(detector, windows),
    )
    with pytest.raises(ProtocolError):
        decode_adaptive_detector(DetectorBytes(data[:10]))
    with pytest.raises(ProtocolError):
        decode_adaptive_detector(DetectorBytes(data + b"\x00"))
