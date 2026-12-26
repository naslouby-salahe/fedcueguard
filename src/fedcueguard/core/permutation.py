import numpy as np

from fedcueguard.config import PermutationRules, study_config
from fedcueguard.types import (
    ExchangeSide,
    FloatMatrix,
    FloatVector,
    FrozenRecord,
    ItemCount,
    PermutationStatus,
    RotationLab,
)


class PermutationOutcome(FrozenRecord):
    qualifying_rows: ItemCount
    status: PermutationStatus


def _rules(side: ExchangeSide) -> PermutationRules:
    return study_config().sender if side is ExchangeSide.SENDER else study_config().receiver


def permuted_panel(values: FloatVector, member: RotationLab, side: ExchangeSide) -> FloatMatrix:
    rules = _rules(side)
    seed = [
        member.rotation.seed,
        member.recipient_position(),
        member.lab_position(),
        rules.stream,
    ]
    generator = np.random.default_rng(seed)
    panel: FloatMatrix = np.tile(values, (rules.permutations, 1))
    generator.permuted(panel[1:], axis=1, out=panel[1:])
    return panel


def tail_test(statistics: FloatVector, side: ExchangeSide) -> PermutationOutcome:
    rules = _rules(side)
    rows = ItemCount(statistics[statistics >= statistics[0] - rules.tie_tolerance].size)
    status = PermutationStatus.PASSED if rows <= rules.passing_rows else PermutationStatus.REJECTED
    return PermutationOutcome(qualifying_rows=rows, status=status)
