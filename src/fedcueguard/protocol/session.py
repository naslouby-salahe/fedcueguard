from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.core.certificate import certify
from fedcueguard.core.partition import gap_cut
from fedcueguard.protocol.wire import (
    CoefficientBox,
    Opening,
    PeerStream,
    PlaneMessage,
    accept_plane,
    coefficient_box,
    open_stream,
    opening_message,
    plane_message,
)
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    Architecture,
    ByteCount,
    FloatMatrix,
    FloatVector,
    IntVector,
    ItemCount,
    Membership,
)


@dataclass(frozen=True, slots=True)
class SenderSize:
    mask: ByteCount
    plane: ByteCount


@dataclass(frozen=True, slots=True)
class Exchange:
    groups: FloatVector
    planes: ItemCount
    rounds: ItemCount
    payload: ByteCount


@dataclass(frozen=True, slots=True)
class _Session:
    moments: Mapping[Architecture, IntVector]
    openings: tuple[Opening, ...]


@dataclass(frozen=True, slots=True)
class _State:
    streams: tuple[PeerStream, ...]
    messages: tuple[PlaneMessage, ...]


def payload_bytes(
    planned: ItemCount, sizes: tuple[SenderSize, ...], planes: ItemCount, replies: ItemCount
) -> ByteCount:
    sent = sum(size.mask + planes * size.plane + replies for size in sizes)
    return ByteCount(planned + sent)


def _open(hosts: FloatMatrix, session: _Session) -> _State:
    width = ItemCount(np.size(hosts, axis=1))
    return _State(tuple(open_stream(message, width) for message in session.openings), ())


def _next_plane(session: _Session, state: _State, index: ItemCount) -> _State:
    messages = tuple(
        plane_message(stream.sender, session.moments[stream.sender], index)
        for stream in state.streams
    )
    streams = tuple(map(accept_plane, state.streams, messages))
    return _State(streams, messages)


def _sizes(session: _Session, state: _State) -> tuple[SenderSize, ...]:
    return tuple(
        SenderSize(ByteCount(len(opening.mask)), ByteCount(len(message.payload)))
        for opening, message in zip(session.openings, state.messages, strict=True)
    )


def _session(moments: Mapping[Architecture, IntVector]) -> _Session:
    return _Session(moments, tuple(map(opening_message, moments, moments.values())))


def _silent(planned: ItemCount) -> Exchange:
    return Exchange(np.empty(0), ItemCount(0), ItemCount(0), ByteCount(planned))


def _grouping(hosts: FloatMatrix, box: CoefficientBox) -> FloatVector:
    return gap_cut(hosts.astype(np.int64) @ box.center)


@step
def progressive_exchange(
    hosts: FloatMatrix, moments: Mapping[Architecture, IntVector], planned: ItemCount
) -> Exchange:
    if not moments:
        return _silent(planned)
    bits = study_config().teacher.fraction_bits
    first = study_config().protocol.initial_planes
    session = _session(moments)
    state = _open(hosts, session)
    if not any(stream.active.size for stream in state.streams):
        sizes = tuple(
            SenderSize(ByteCount(len(opening.mask)), ByteCount(0)) for opening in session.openings
        )
        return Exchange(
            np.full(len(hosts), Membership.UNDECIDED, dtype=np.float64),
            ItemCount(0),
            ItemCount(0),
            payload_bytes(planned, sizes, ItemCount(0), ItemCount(0)),
        )
    for index in range(1, bits + 1):
        state = _next_plane(session, state, ItemCount(index))
        if first <= index < bits:
            box = coefficient_box(state.streams)
            if certify(hosts, box.center, box.radius):
                break
    planes = state.streams[0].received
    replies = ItemCount(min(planes, bits - 1) - (first - 1))
    return Exchange(
        _grouping(hosts, coefficient_box(state.streams)),
        planes,
        ItemCount(planes - first + 1),
        payload_bytes(planned, _sizes(session, state), planes, replies),
    )


@step
def midpoint_exchange(
    hosts: FloatMatrix,
    moments: Mapping[Architecture, IntVector],
    planned: ItemCount,
    planes: ItemCount,
) -> Exchange:
    if not moments:
        return _silent(planned)
    session = _session(moments)
    state = _open(hosts, session)
    for index in range(1, planes + 1):
        state = _next_plane(session, state, ItemCount(index))
    payload = payload_bytes(planned, _sizes(session, state), planes, ItemCount(0))
    return Exchange(_grouping(hosts, coefficient_box(state.streams)), planes, ItemCount(1), payload)
