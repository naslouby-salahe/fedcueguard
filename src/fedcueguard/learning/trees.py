from dataclasses import dataclass

import numpy as np

from fedcueguard.types import (
    DataIntegrityError,
    FloatMatrix,
    FloatVector,
    IntVector,
    NodeIndex,
    TreeBytes,
    WindowMatrix,
)


@dataclass(frozen=True, slots=True)
class TreeArrays:
    left: IntVector
    right: IntVector
    feature: IntVector
    threshold: FloatVector
    leaf: FloatVector


@dataclass(frozen=True, slots=True)
class _Nodes:
    columns: IntVector
    values: FloatVector
    samples: WindowMatrix
    out: FloatVector


def _marker() -> NodeIndex:
    return NodeIndex(np.iinfo(np.uint8).max)


def _little() -> np.dtype[np.float32]:
    return np.dtype(np.float32).newbyteorder("<")


def _preorder(tree: TreeArrays) -> IntVector:
    order: list[NodeIndex] = []
    pending = [NodeIndex(0)]
    while pending:
        node = pending.pop()
        order.append(node)
        if tree.left.item(node) >= 0:
            pending.append(NodeIndex(tree.right.item(node)))
            pending.append(NodeIndex(tree.left.item(node)))
    return np.array(order, dtype=np.intp)


def encode_tree(tree: TreeArrays) -> TreeBytes:
    order = _preorder(tree)
    leaf = np.less(tree.left[order], 0)
    internal = tree.feature[order][~leaf]
    if np.any((internal < 0) | (internal >= _marker())):
        raise DataIntegrityError("A tree feature index does not fit before the leaf marker")
    cut = tree.threshold[order]
    single = cut.astype(np.float32)
    down = np.where(single > cut, np.nextafter(single, np.float32(-np.inf)), single)
    values = np.where(leaf, tree.leaf[order].astype(np.float32), down).astype(_little())
    columns = np.where(leaf, _marker(), tree.feature[order]).astype(np.uint8)
    nodes = np.concatenate(
        [columns[:, np.newaxis], values.view(np.uint8).reshape(order.size, -1)], axis=1
    )
    return TreeBytes(nodes.tobytes())


def _visit(nodes: _Nodes, position: NodeIndex, ids: IntVector) -> NodeIndex:
    if position >= nodes.columns.size:
        raise DataIntegrityError("An encoded tree ends before its last branch is complete")
    column = nodes.columns.item(position)
    if column == _marker():
        nodes.out[ids] = nodes.values.item(position)
        return NodeIndex(position + 1)
    found = nodes.samples.ravel().take(ids * len(nodes.samples.T) + column)
    left = np.less_equal(found, nodes.values.item(position))
    after = _visit(nodes, NodeIndex(position + 1), ids[left])
    return _visit(nodes, after, ids[~left])


def replay_tree(data: TreeBytes, samples: FloatMatrix) -> FloatVector:
    width = np.dtype(np.float32).itemsize + 1
    if len(data) % width:
        raise DataIntegrityError("An encoded tree is not a whole number of nodes")
    raw = np.frombuffer(data, dtype=np.uint8).reshape(-1, width)
    values = np.ascontiguousarray(raw[:, 1:]).view(_little()).reshape(-1).astype(np.float64)
    nodes = _Nodes(
        raw[:, 0].astype(np.intp),
        values,
        samples.astype(np.float32),
        np.empty(len(samples), dtype=np.float64),
    )
    end = _visit(nodes, NodeIndex(0), np.arange(len(samples)))
    if end != len(raw):
        raise DataIntegrityError("An encoded tree holds nodes beyond its last branch")
    return nodes.out
