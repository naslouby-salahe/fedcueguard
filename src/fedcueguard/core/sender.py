import numpy as np

from fedcueguard.core.cue import standardize
from fedcueguard.core.permutation import permuted_panel, tail_test
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    ExchangeSide,
    FloatMatrix,
    FloatVector,
    FrozenRecord,
    ItemCount,
    PermutationStatus,
    RotationLab,
)


class SenderResult(FrozenRecord):
    sender: RotationLab
    qualifying_rows: ItemCount
    status: PermutationStatus


@step
def screen_sender(cue: FloatVector, hosts: FloatMatrix, sender: RotationLab) -> SenderResult:
    observed = standardize(cue)
    panel = permuted_panel(observed, sender, ExchangeSide.SENDER)
    energies = np.square(panel @ hosts / max(observed.size, 1)).sum(axis=1)
    outcome = tail_test(energies, ExchangeSide.SENDER)
    return SenderResult(
        sender=sender, qualifying_rows=outcome.qualifying_rows, status=outcome.status
    )
