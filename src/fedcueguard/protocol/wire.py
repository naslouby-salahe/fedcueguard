from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    Architecture,
    IntVector,
    ItemCount,
    MaskBytes,
    PlaneBytes,
    ProtocolError,
    Unit,
    WireField,
)


@dataclass(frozen=True, slots=True)
class Opening:
    sender: Architecture
    mask: MaskBytes


@dataclass(frozen=True, slots=True)
class PlaneMessage:
    sender: Architecture
    index: ItemCount
    payload: PlaneBytes


@dataclass(frozen=True, slots=True)
class PeerStream:
    sender: Architecture
    width: ItemCount
    active: IntVector
    prefix: IntVector
    received: ItemCount


@dataclass(frozen=True, slots=True)
class CoefficientBox:
    center: IntVector
    radius: IntVector


def unpack_bits(payload: MaskBytes | PlaneBytes, count: ItemCount, field: WireField) -> IntVector:
    expected = -(-count // Unit.BITS_PER_BYTE)
    if len(payload) != expected:
        raise ProtocolError(f"The {field} has the wrong size: {len(payload)}, not {expected}")
    bits = np.unpackbits(np.frombuffer(payload, dtype=np.uint8)).astype(np.int64)
    if bits[count:].any():
        raise ProtocolError(f"The {field} has padding bits set")
    return bits[:count]


@step
def opening_message(sender: Architecture, moment: IntVector) -> Opening:
    return Opening(sender, MaskBytes(np.packbits(np.not_equal(moment, 0)).tobytes()))


@step
def plane_message(sender: Architecture, moment: IntVector, index: ItemCount) -> PlaneMessage:
    bits = study_config().teacher.fraction_bits
    offset = moment[moment != 0] + (1 << (bits - 1))
    plane = ((offset >> (bits - index)) & 1).astype(np.uint8)
    return PlaneMessage(sender, index, PlaneBytes(np.packbits(plane).tobytes()))


@step
def open_stream(message: Opening, width: ItemCount) -> PeerStream:
    active = np.flatnonzero(unpack_bits(message.mask, width, WireField.MASK))
    prefix = np.zeros(active.size, dtype=np.int64)
    return PeerStream(message.sender, width, active, prefix, ItemCount(0))


@step
def accept_plane(stream: PeerStream, message: PlaneMessage) -> PeerStream:
    if message.sender is not stream.sender:
        raise ProtocolError(f"A plane from the wrong sender: {message.sender}")
    if message.index != stream.received + 1 or message.index > study_config().teacher.fraction_bits:
        raise ProtocolError(f"A plane out of order: {message.index} after {stream.received}")
    bits = unpack_bits(message.payload, ItemCount(stream.active.size), WireField.PLANE)
    prefix = 2 * stream.prefix + bits
    return PeerStream(stream.sender, stream.width, stream.active, prefix, message.index)


@step
def coefficient_box(streams: tuple[PeerStream, ...]) -> CoefficientBox:
    bits = study_config().teacher.fraction_bits
    lower = np.zeros(streams[0].width, dtype=np.int64)
    upper = np.zeros(streams[0].width, dtype=np.int64)
    for stream in streams:
        unit = 1 << (bits - stream.received)
        floor = unit * stream.prefix - (1 << (bits - 1))
        lower[stream.active] += floor
        upper[stream.active] += floor + unit - 1
    return CoefficientBox(lower + upper, upper - lower)
