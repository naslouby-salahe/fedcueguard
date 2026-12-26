import numpy as np
import pytest

from fedcueguard.protocol.wire import (
    accept_plane,
    coefficient_box,
    open_stream,
    opening_message,
    plane_message,
)
from fedcueguard.types import (
    Architecture,
    IntVector,
    ItemCount,
    MaskBytes,
    PlaneBytes,
    ProtocolError,
)


def _moment(seed: int, width: int = 167) -> IntVector:
    generator = np.random.default_rng(seed)
    values = generator.integers(-(2**23), 2**23, size=width)
    values[generator.random(width) < 0.4] = 0
    values[:2] = (2**23 - 1, -(2**23))
    return values


def test_every_plane_narrows_an_interval_that_always_holds_the_true_sum() -> None:
    moments = {Architecture.ARM: _moment(1), Architecture.MIPS: _moment(2)}
    streams = [
        open_stream(opening_message(lab, moment), ItemCount(167)) for lab, moment in moments.items()
    ]
    total = 2 * np.sum(list(moments.values()), axis=0, dtype=np.int64)
    widest = np.iinfo(np.int64).max
    for index in range(1, 25):
        streams = [
            accept_plane(
                stream, plane_message(stream.sender, moments[stream.sender], ItemCount(index))
            )
            for stream in streams
        ]
        box = coefficient_box(tuple(streams))
        assert np.all(np.abs(total - box.center) <= box.radius), index
        assert box.radius.max() < widest
        widest = box.radius.max().item()
    final = coefficient_box(tuple(streams))
    assert np.array_equal(final.center, total)
    assert not final.radius.any()


def test_a_mask_of_167_coordinates_takes_21_bytes_and_a_plane_one_bit_per_nonzero() -> None:
    moment = _moment(3)
    opening = opening_message(Architecture.ARM, moment)
    plane = plane_message(Architecture.ARM, moment, ItemCount(1))
    assert len(opening.mask) == 21
    assert len(plane.payload) == -(-np.count_nonzero(moment) // 8)


@pytest.mark.parametrize("mask", [MaskBytes(b"\0" * 20), MaskBytes(b"\0" * 20 + b"\1")])
def test_a_mask_of_the_wrong_size_or_with_padding_bits_is_refused(mask: MaskBytes) -> None:
    opening = opening_message(Architecture.ARM, _moment(4))
    forged = type(opening)(opening.sender, mask)
    width = ItemCount(167)
    with pytest.raises(ProtocolError, match="mask"):
        _ = open_stream(forged, width)


def test_planes_out_of_order_from_another_sender_or_of_the_wrong_size_are_refused() -> None:
    moment = _moment(5)
    stream = open_stream(opening_message(Architecture.ARM, moment), ItemCount(167))
    good = plane_message(Architecture.ARM, moment, ItemCount(1))
    for message, complaint in [
        (plane_message(Architecture.ARM, moment, ItemCount(2)), "order"),
        (plane_message(Architecture.MIPS, moment, ItemCount(1)), "sender"),
        (type(good)(good.sender, good.index, PlaneBytes(good.payload[:-1])), "size"),
    ]:
        with pytest.raises(ProtocolError, match=complaint):
            _ = accept_plane(stream, message)
