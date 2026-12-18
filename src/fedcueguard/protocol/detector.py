import math
import struct
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.learning.adaptive_ferns import (
    AdaptiveTest,
    invariant_pooled_summary,
    project_tests,
)
from fedcueguard.learning.ferns import Quantized, cell_ids, project, score_windows
from fedcueguard.protocol.wire import unpack_bits
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    ColumnIndex,
    CycleCount,
    DetectorBytes,
    FloatMatrix,
    FloatVector,
    IntMatrix,
    IntVector,
    ItemCount,
    MaskBytes,
    PackFormat,
    ProtocolError,
    ScoreValue,
    Share,
    ThresholdValue,
    Unit,
    UploadBytes,
    UploadPrecision,
    WireField,
    WireFormat,
)


@dataclass(frozen=True, slots=True)
class Detector:
    layout: IntMatrix
    levels: Quantized
    threshold: ScoreValue | None


@dataclass(frozen=True, slots=True)
class AdaptiveDetector:
    tests: tuple[AdaptiveTest, ...]
    layout: IntMatrix
    levels: Quantized
    threshold: ScoreValue | None


def _bitmap_bytes(count: ItemCount) -> ItemCount:
    return ItemCount(-(-count // Unit.BITS_PER_BYTE))


def _format_for(precision: UploadPrecision) -> tuple[UploadPrecision, WireFormat]:
    match precision:
        case UploadPrecision.FLOAT32:
            return precision, WireFormat.SINGLE
        case UploadPrecision.UINT16:
            return precision, WireFormat.COUNT
        case UploadPrecision.UINT8:
            return precision, WireFormat.COLUMN


def _upload_values(
    data: UploadBytes, head: ItemCount, fmt: WireFormat, precision: UploadPrecision
) -> FloatVector:
    values = np.frombuffer(data, dtype=fmt, offset=head)
    if precision is UploadPrecision.FLOAT32:
        if not np.all((values > 0) & (values <= 1)):
            raise ProtocolError("Marked histogram frequencies must be finite and in (0, 1]")
        return np.asarray(values, dtype=np.float64)
    if not np.all(values > 0):
        raise ProtocolError("Marked quantized histogram frequencies must be positive")
    return np.asarray(values / np.iinfo(np.dtype(fmt)).max, dtype=np.float64)


@step
def encode_upload_precision(summary: FloatMatrix, precision: UploadPrecision) -> UploadBytes:
    chosen, fmt = _format_for(precision)
    flat = np.ravel(summary)
    if not np.all(np.isfinite(flat) & (flat >= 0)) or np.any(
        np.asarray(flat, dtype=WireFormat.SINGLE) > 1
    ):
        raise ProtocolError("Histogram frequencies must be finite and in [0, 1]")
    if chosen is UploadPrecision.FLOAT32:
        used = np.not_equal(flat, 0)
        values = np.asarray(flat[used], dtype=fmt)
    else:
        limit = np.iinfo(np.dtype(fmt)).max
        quantized = np.rint(np.clip(flat, 0, 1) * limit).astype(fmt)
        used = np.not_equal(quantized, 0)
        values = quantized[used]
    return UploadBytes(np.packbits(used).tobytes() + values.tobytes())


@step
def encode_upload(summary: FloatMatrix) -> UploadBytes:
    precision = study_config().compact.upload_precision
    return encode_upload_precision(summary, precision)


@step
def decode_upload_precision(
    data: UploadBytes, cells: ItemCount, precision: UploadPrecision
) -> FloatMatrix:
    size = ItemCount(2 * cells)
    head = _bitmap_bytes(size)
    if len(data) < head:
        raise ProtocolError(f"The upload is shorter than its bitmap: {len(data)} bytes")
    used = np.asarray(unpack_bits(MaskBytes(data[:head]), size, WireField.UPLOAD), dtype=np.bool_)
    marks = np.count_nonzero(used)
    chosen, fmt = _format_for(precision)
    width = np.dtype(fmt).itemsize
    if len(data) - head != width * marks:
        raise ProtocolError(f"The upload has {len(data) - head} value bytes for {marks} marks")
    decoded = np.zeros(size, dtype=np.float64)
    decoded[used] = _upload_values(data, head, fmt, chosen)
    return decoded.reshape(2, cells)


@step
def decode_upload(data: UploadBytes, cells: ItemCount) -> FloatMatrix:
    precision = study_config().compact.upload_precision
    return decode_upload_precision(data, cells, precision)


@step
def aggregate_uploads_precision(
    uploads: Sequence[UploadBytes], cells: ItemCount, precision: UploadPrecision
) -> FloatMatrix:
    return np.mean(
        [decode_upload_precision(upload, cells, precision) for upload in uploads], axis=0
    )


@step
def aggregate_uploads(uploads: Sequence[UploadBytes], cells: ItemCount) -> FloatMatrix:
    return np.mean([decode_upload(upload, cells) for upload in uploads], axis=0)


@step
def aggregate_invariant_uploads(
    uploads: Sequence[UploadBytes],
    cells: ItemCount,
    precision: UploadPrecision,
    worst_mix: Share,
) -> FloatMatrix:
    decoded = [decode_upload_precision(upload, cells, precision) for upload in uploads]
    return invariant_pooled_summary(decoded, worst_mix)


def _levels_bytes(levels: Quantized) -> DetectorBytes:
    scale = np.asarray(levels.scale, dtype=WireFormat.SINGLE).tobytes()
    used = np.not_equal(levels.codes, 0)
    return DetectorBytes(scale + np.packbits(used).tobytes() + levels.codes[used].tobytes())


@step
def encode_detector(detector: Detector) -> DetectorBytes:
    groups = len(detector.layout.T)
    columns = detector.layout[0, :]
    if np.any(columns > np.iinfo(WireFormat.COLUMN).max):
        raise ProtocolError("A column index does not fit one byte")
    threshold = math.inf if detector.threshold is None else detector.threshold
    header = np.asarray(groups, dtype=WireFormat.COUNT).tobytes()
    header += np.asarray(threshold, dtype=WireFormat.THRESHOLD).tobytes()
    cycles = np.asarray(columns, dtype=WireFormat.COLUMN).tobytes()
    return DetectorBytes(header + cycles + _levels_bytes(detector.levels))


def _need(data: DetectorBytes, length: ItemCount) -> None:
    if len(data) < length:
        raise ProtocolError(f"The detector is truncated: {len(data)} of {length} bytes")


def _threshold(value: np.float64) -> ScoreValue | None:
    if np.isnan(value) or np.isneginf(value):
        raise ProtocolError("The detector threshold is not a number")
    return None if np.isinf(value) else ScoreValue(value.item())


def _build_cyclic_layout(columns: IntMatrix, limit: ItemCount) -> IntMatrix:
    bits = study_config().compact.cell_bits
    if np.any(columns >= limit):
        raise ProtocolError(f"A detector column index reaches {limit} or above")
    ordered = np.sort(columns, axis=1)
    if np.any(np.equal(np.diff(ordered), 0)) or np.any(np.not_equal(ordered, ordered[0, :])):
        raise ProtocolError("Every cycle must permute the same distinct features")
    return np.stack([np.roll(columns, shift, axis=1).ravel() for shift in range(bits)])


def _levels(data: DetectorBytes, start: ItemCount, cells: ItemCount) -> Quantized:
    _need(data, ItemCount(start + np.dtype(WireFormat.SINGLE).itemsize))
    raw = np.frombuffer(data, dtype=WireFormat.SINGLE, count=1, offset=start)
    scale = np.float32(np.asarray(raw, dtype=np.float32).item(0))
    if not np.isfinite(scale) or scale < 0:
        raise ProtocolError(f"The detector scale is invalid: {scale}")
    first = ItemCount(start + np.dtype(WireFormat.SINGLE).itemsize)
    last = ItemCount(first + _bitmap_bytes(cells))
    _need(data, last)
    marks = unpack_bits(MaskBytes(data[first:last]), cells, WireField.DETECTOR)
    used = np.asarray(marks, dtype=np.bool_)
    values = np.frombuffer(data, dtype=WireFormat.LEVEL, offset=last)
    if values.size != np.count_nonzero(used):
        raise ProtocolError(
            f"The detector holds {values.size} levels for {np.count_nonzero(used)} marks"
        )
    limit = (1 << (study_config().compact.level_bits - 1)) - 1
    if np.any(np.equal(values, 0)) or np.any(np.abs(values.astype(np.int16)) > limit):
        raise ProtocolError("Marked detector levels must be nonzero and within signed range")
    codes = np.zeros(cells, dtype=np.int8)
    codes[used] = values
    return Quantized(scale, codes)


@step
def decode_detector_cycles(
    data: DetectorBytes, cycles: CycleCount, width_limit: ItemCount | None = None
) -> Detector:
    rules = study_config().compact
    width = ItemCount(np.dtype(WireFormat.COUNT).itemsize)
    head = ItemCount(width + np.dtype(WireFormat.THRESHOLD).itemsize)
    _need(data, head)
    groups = int.from_bytes(data[:width], "little")
    raw = np.frombuffer(data, dtype=WireFormat.THRESHOLD, count=1, offset=width)
    threshold = np.asarray(raw, dtype=np.float64).item(0)
    if not groups or groups % cycles:
        raise ProtocolError(f"{groups} groups do not divide into {cycles} cycles")
    _need(data, ItemCount(head + groups))
    columns = np.frombuffer(data, dtype=WireFormat.COLUMN, count=groups, offset=head)
    levels = _levels(data, ItemCount(head + groups), ItemCount(groups << rules.cell_bits))
    limit = width_limit or ItemCount(len(study_config().contract.network_columns))
    layout = _build_cyclic_layout(np.asarray(columns, dtype=np.int64).reshape(cycles, -1), limit)
    return Detector(layout, levels, _threshold(np.float64(threshold)))


@step
def decode_detector(data: DetectorBytes) -> Detector:
    cycles = study_config().compact.cycles
    return decode_detector_cycles(data, cycles)


@step
def detector_scores(detector: Detector, windows: FloatMatrix) -> FloatVector:
    ids = cell_ids(project(windows, detector.layout))
    return score_windows(ids, detector.levels.values())


@step
def encode_adaptive_detector(detector: AdaptiveDetector, cycles: CycleCount) -> DetectorBytes:
    groups = len(detector.layout.T)
    tests_count = len(detector.tests)
    if not tests_count or not groups or groups % cycles:
        raise ProtocolError("Adaptive detector dimensions are inconsistent with cycle count")
    columns = detector.layout[0, :]
    test_cols = np.array([t.column for t in detector.tests], dtype=np.int64)
    byte_max = np.iinfo(WireFormat.COLUMN).max
    if np.any(columns > byte_max) or np.any(test_cols > byte_max):
        raise ProtocolError("A column or test index does not fit one byte")
    threshold = math.inf if detector.threshold is None else detector.threshold
    header = struct.pack(PackFormat.ADAPTIVE_HEADER, cycles, tests_count, groups, threshold)
    cols_bytes = np.asarray(test_cols, dtype=WireFormat.COLUMN).tobytes()
    thresh_bytes = np.asarray(
        [t.threshold for t in detector.tests], dtype=WireFormat.SINGLE
    ).tobytes()
    cycles_bytes = np.asarray(columns, dtype=WireFormat.COLUMN).tobytes()
    return DetectorBytes(
        header + cols_bytes + thresh_bytes + cycles_bytes + _levels_bytes(detector.levels)
    )


@step
def decode_adaptive_detector(data: DetectorBytes) -> AdaptiveDetector:
    rules = study_config().compact
    head = ItemCount(struct.calcsize(PackFormat.ADAPTIVE_HEADER))
    _need(data, head)
    short_bytes = np.dtype(WireFormat.COUNT).itemsize
    cycles = int.from_bytes(data[:short_bytes], "little")
    tests_count = int.from_bytes(data[short_bytes : 2 * short_bytes], "little")
    fields_end = 2 * short_bytes + short_bytes
    groups = int.from_bytes(data[2 * short_bytes : fields_end], "little")
    raw_thresh_val = np.frombuffer(data, dtype=WireFormat.THRESHOLD, count=1, offset=fields_end)
    threshold = np.asarray(raw_thresh_val, dtype=np.float64).item(0)
    if cycles < 1 or tests_count < 1 or groups < 1 or groups % cycles:
        raise ProtocolError(f"{groups} groups do not divide into {cycles} cycles")
    cols_end = ItemCount(head + tests_count)
    thresh_end = ItemCount(cols_end + tests_count * np.dtype(WireFormat.SINGLE).itemsize)
    groups_end = ItemCount(thresh_end + groups)
    _need(data, groups_end)
    cols_vec: IntVector = np.asarray(
        np.frombuffer(data, dtype=WireFormat.COLUMN, count=tests_count, offset=head),
        dtype=np.int64,
    )
    thresh_vec: FloatVector = np.asarray(
        np.frombuffer(data, dtype=WireFormat.SINGLE, count=tests_count, offset=cols_end),
        dtype=np.float64,
    )
    if not np.all(np.isfinite(thresh_vec)):
        raise ProtocolError("Adaptive test threshold must be finite")
    columns = np.frombuffer(data, dtype=WireFormat.COLUMN, count=groups, offset=thresh_end)
    levels = _levels(data, groups_end, ItemCount(groups << rules.cell_bits))
    layout = _build_cyclic_layout(
        np.asarray(columns, dtype=np.int64).reshape(cycles, -1),
        ItemCount(tests_count),
    )
    tests = tuple(
        AdaptiveTest(ColumnIndex(cols_vec.item(idx)), ThresholdValue(thresh_vec.item(idx)))
        for idx in range(tests_count)
    )
    return AdaptiveDetector(tests, layout, levels, _threshold(np.float64(threshold)))


@step
def adaptive_detector_scores(detector: AdaptiveDetector, windows: FloatMatrix) -> FloatVector:
    ids = cell_ids(project_tests(windows, detector.tests, detector.layout))
    return score_windows(ids, detector.levels.values())
