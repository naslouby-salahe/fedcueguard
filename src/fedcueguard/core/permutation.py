import numpy as np

from fedcueguard.config import PermutationRules, study_config
from fedcueguard.types import (
    Architecture,
    FloatMatrix,
    FloatVector,
    FrozenRecord,
    ItemCount,
    PermutationStatus,
    RotationLab,
    TestSide,
)


class PermutationOutcome(FrozenRecord):
    qualifying_rows: ItemCount
    status: PermutationStatus


def _rules(side: TestSide) -> PermutationRules:
    return study_config().sender if side is TestSide.SENDER else study_config().receiver


def permuted_panel(values: FloatVector, member: RotationLab, side: TestSide) -> FloatMatrix:
    rules = _rules(side)
    architectures = list(Architecture)
    trained = [lab for lab in architectures if lab is not member.rotation.recipient]
    seed = [
        member.rotation.seed,
        architectures.index(member.rotation.recipient),
        trained.index(member.lab),
        rules.stream,
    ]
    generator = np.random.default_rng(seed)
    panel: FloatMatrix = np.tile(values, (rules.permutations, 1))
    for row in range(1, rules.permutations):
        panel[row] = generator.permutation(values)
    return panel


def tail_test(statistics: FloatVector, side: TestSide) -> PermutationOutcome:
    rules = _rules(side)
    rows = ItemCount(statistics[statistics >= statistics[0] - rules.tie_tolerance].size)
    status = PermutationStatus.PASSED if rows <= rules.passing_rows else PermutationStatus.REJECTED
    return PermutationOutcome(qualifying_rows=rows, status=status)
