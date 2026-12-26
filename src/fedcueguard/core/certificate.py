from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.core.partition import gap_cut, trimmed_count
from fedcueguard.runtime.logs import step
from fedcueguard.types import BoolMatrix, FloatMatrix, IntMatrix, IntVector, ItemCount, Switch


@dataclass(frozen=True, slots=True)
class _Block:
    rows: IntMatrix
    scores: IntVector
    distance: IntMatrix


@dataclass(frozen=True, slots=True)
class _Separation:
    upper: IntMatrix
    lower: IntMatrix
    margins: IntMatrix
    radius: IntVector
    trim: ItemCount


def _largest_closed(edges: BoolMatrix) -> ItemCount:
    from scipy.sparse import csr_array
    from scipy.sparse.csgraph import connected_components

    count, labels = connected_components(csr_array(edges), directed=True, connection="strong")
    tails, heads = np.nonzero(edges)
    entered = labels[heads][labels[tails] != labels[heads]]
    sizes = np.bincount(labels, minlength=count)
    sizes[entered] = labels.size
    return ItemCount(labels.size - sizes.min().item())


def _shared_proof(cross: _Separation, difference: IntVector, needed: IntMatrix) -> Switch:
    upper, lower = np.nonzero(cross.margins <= needed)
    if upper.size > study_config().protocol.refinement_limit:
        return Switch(0)
    support = np.flatnonzero(difference)
    spread = cross.upper[upper][:, support] - cross.lower[lower][:, support]
    overlap = np.equal(spread, difference[support]) @ cross.radius[support]
    unproven = np.flatnonzero(cross.margins[upper, lower] + 2 * overlap <= needed)
    return Switch(not unproven.size)


def _closed_below_trim(block: _Block, cross: _Separation) -> Switch:
    scores = block.scores
    needed: IntMatrix = scores[np.newaxis, :] - scores[:, np.newaxis] + block.distance
    edges: BoolMatrix = needed < cross.margins.min()
    if _largest_closed(edges) < cross.trim:
        return Switch(1)
    for first in range(scores.size - 1):
        for tail, head in ((first, first + 1), (first + 1, first)):
            if not edges[tail, head]:
                difference = (block.rows[head : head + 1] - block.rows[tail : tail + 1]).reshape(-1)
                edges[tail, head] = _shared_proof(cross, difference, needed[tail : tail + 1, head])
    return Switch(_largest_closed(edges) < cross.trim)


def _block(rows: IntMatrix, scores: IntVector, distance: IntMatrix, members: IntVector) -> _Block:
    ordered = members[np.argsort(scores[members], kind="stable")]
    return _Block(rows[ordered], scores[ordered], distance[ordered][:, ordered])


def _mirrored(block: _Block) -> _Block:
    return _Block(-block.rows, -block.scores, block.distance)


@step
def certify(hosts: FloatMatrix, center: IntVector, radius: IntVector) -> Switch:
    rows = hosts.astype(np.int64)
    scores = rows @ center
    groups = gap_cut(scores)
    upper, lower = np.flatnonzero(np.equal(groups, 1)), np.flatnonzero(np.equal(groups, 0))
    if not upper.size:
        return Switch(0)
    own = hosts @ radius
    shared = (hosts * radius) @ hosts.T
    distance: IntMatrix = (own[:, np.newaxis] + own[np.newaxis, :] - 2 * shared).astype(np.int64)
    margins: IntMatrix = scores[upper][:, np.newaxis] - scores[lower][np.newaxis, :]
    margins = margins - distance[upper][:, lower]
    if margins.min() <= 0:
        return Switch(0)
    trim = trimmed_count(ItemCount(scores.size))
    cross = _Separation(rows[upper], rows[lower], margins, radius, trim)
    return Switch(
        _closed_below_trim(_block(rows, scores, distance, lower), cross)
        and _closed_below_trim(_mirrored(_block(rows, scores, distance, upper)), cross)
    )
