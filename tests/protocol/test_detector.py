import math
import struct

import numpy as np
import pytest

from fedcueguard.learning.ferns import cyclic_layout, quantize
from fedcueguard.protocol.detector import (
    Detector,
    aggregate_uploads,
    decode_detector,
    decode_upload,
    detector_scores,
    encode_detector,
    encode_upload,
)
from fedcueguard.types import (
    DetectorBytes,
    FloatMatrix,
    ItemCount,
    ProtocolError,
    Repetition,
    ScoreValue,
    Seed,
    UploadBytes,
)


def _summary() -> FloatMatrix:
    generator = np.random.default_rng(3)
    summary = generator.random((2, 128))
    summary[generator.random((2, 128)) < 0.6] = 0
    return summary


def _detector(threshold: ScoreValue | None) -> Detector:
    layout = cyclic_layout(np.arange(7), Seed(41), Repetition(5))
    weights = np.random.default_rng(4).normal(size=len(layout.T) * 64)
    weights[np.random.default_rng(5).random(len(weights)) < 0.7] = 0
    return Detector(layout, quantize(weights), threshold)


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


def test_a_detector_round_trips_with_its_exact_size_and_scores() -> None:
    detector = _detector(ScoreValue(0.25))
    data = encode_detector(detector)
    groups = len(detector.layout.T)
    kept = np.count_nonzero(detector.levels.codes)
    header = struct.calcsize("<Hd")
    assert len(data) == header + groups + 4 + groups * 64 // 8 + kept
    decoded = decode_detector(data)
    np.testing.assert_array_equal(decoded.layout, detector.layout)
    np.testing.assert_array_equal(decoded.levels.codes, detector.levels.codes)
    assert decoded.levels.scale == detector.levels.scale
    assert decoded.threshold == detector.threshold
    windows = np.random.default_rng(6).normal(size=(50, 7))
    np.testing.assert_array_equal(
        detector_scores(decoded, windows), detector_scores(detector, windows)
    )


def test_an_uncalibrated_detector_keeps_an_infinite_threshold_and_abstains() -> None:
    data = encode_detector(_detector(None))
    assert struct.unpack_from("<Hd", data)[1] == math.inf
    assert decode_detector(data).threshold is None


@pytest.mark.parametrize("cut", [0, 5, 20, -1])
def test_a_truncated_detector_is_refused(cut: int) -> None:
    data = encode_detector(_detector(ScoreValue(0.25)))
    with pytest.raises(ProtocolError):
        decode_detector(DetectorBytes(data[:cut]))


def test_a_detector_with_surplus_bytes_or_a_wrong_group_count_is_refused() -> None:
    data = encode_detector(_detector(ScoreValue(0.25)))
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
