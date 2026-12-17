import numpy as np
import pytest

from fedcueguard.learning.trees import TreeArrays, encode_tree, replay_tree
from fedcueguard.types import DataIntegrityError, TreeBytes

NODE = np.dtype([("column", "u1"), ("value", "<f4")])
SPLIT = 0.1
ULP = 2.0**-27


def _tree() -> TreeArrays:
    return TreeArrays(
        left=np.array([2, 3, -1, -1, -1], dtype=np.int64),
        right=np.array([1, 4, -1, -1, -1], dtype=np.int64),
        feature=np.array([1, 0, -2, -2, -2], dtype=np.int64),
        threshold=np.array([SPLIT, 3.0, -2.0, -2.0, -2.0]),
        leaf=np.array([9.0, 9.0, 2.0, 5.0, 7.0]),
    )


def _nodes(*items: tuple[int, float]) -> bytes:
    return np.array(list(items), dtype=NODE).tobytes()


def test_the_nodes_are_written_in_preorder_whatever_order_the_learner_numbered_them() -> None:
    rounded = float(np.float32(SPLIT)) - ULP
    found = encode_tree(_tree())
    assert found == _nodes((1, rounded), (255, 2.0), (0, 3.0), (255, 5.0), (255, 7.0))
    assert len(found) == 25


def test_a_split_threshold_is_rounded_down_so_float32_inputs_route_as_they_did() -> None:
    nodes = np.frombuffer(encode_tree(_tree()), dtype=NODE)
    stored = np.asarray(nodes["value"], dtype=np.float32).item(0)
    assert float(stored) <= SPLIT
    assert float(stored) + ULP > SPLIT


def test_replay_routes_float32_inputs_like_the_original_tree_including_at_the_threshold() -> None:
    above = float(np.float32(SPLIT))
    below = above - ULP
    samples = np.array([[0.0, below], [0.0, above], [3.0, 0.0], [4.0, 9.0], [-4.0, 9.0]])
    found = replay_tree(encode_tree(_tree()), samples)
    assert above > SPLIT >= below
    np.testing.assert_array_equal(found, [2.0, 5.0, 2.0, 7.0, 5.0])


def test_a_truncated_or_overlong_tree_is_refused() -> None:
    data = encode_tree(_tree())
    samples = np.zeros((2, 2))
    with pytest.raises(DataIntegrityError):
        replay_tree(TreeBytes(data[:-5]), samples)
    with pytest.raises(DataIntegrityError):
        replay_tree(TreeBytes(data + data[:5]), samples)


@pytest.mark.parametrize("feature", [-1, 255])
def test_encode_tree_refuses_feature_indices_outside_byte_range(feature: int) -> None:
    bad = TreeArrays(
        left=np.array([1, -1, -1], dtype=np.int64),
        right=np.array([2, -1, -1], dtype=np.int64),
        feature=np.array([feature, -2, -2], dtype=np.int64),
        threshold=np.array([0.5, -2.0, -2.0]),
        leaf=np.array([0.0, 1.0, 2.0]),
    )
    with pytest.raises(DataIntegrityError):
        encode_tree(bad)
