import csv
from io import StringIO

import numpy as np

from fedcueguard.experiment.replay.cohort import TransferCohort
from fedcueguard.experiment.replay.transfer_metrics import FrozenFit, transfer_scores
from fedcueguard.types import PaperLabel, ProgramMethod, ScoreValue


def test_frozen_transfer_preserves_prefix_ties_and_averages_by_program() -> None:
    cohort = TransferCohort(
        windows=np.zeros((5, 1)),
        lengths=np.array([2, 1, 2]),
        families=np.array(["Mirai", "Other", "Benign"]),
        distant=np.array([False, True, True]),
    )
    fit = FrozenFit(PaperLabel("mips-41"), ProgramMethod.PLAIN, ScoreValue(0.5))
    output = StringIO()
    transfer_scores(csv.writer(output), fit, cohort, np.array([1.0, 0.0, 1.0, 0.5, 0.5]))
    assert output.getvalue().splitlines() == [
        "mips-41,plain,all,0.5,2,1,1,2,0,1,0.75",
        "mips-41,plain,below99,0.5,1,1,1,1,0,1,1.0",
    ]
