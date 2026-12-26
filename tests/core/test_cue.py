import numpy as np
import pytest

from fedcueguard.core.cue import extract_cue
from fedcueguard.types import CueMode
from tests.support.tables import population, settings, unknown_manifests, with_rules, write_tables


@pytest.mark.parametrize(
    "mode",
    [
        CueMode.SINGLE_COLUMN,
        CueMode.BENIGN_DEVIATION,
        CueMode.MULTICUE_MAXZ,
        CueMode.ROBUST_DEVIATION,
    ],
)
def test_extract_cue_supports_single_column_benign_deviation_and_multicue(mode: CueMode) -> None:
    programs = population()
    doc = settings(
        programs,
        unknown_manifests(),
        {"network_columns": ["dur", "syn", "udp", "icmp"]},
    )
    doc = with_rules(doc, "cue", {"mode": str(mode), "column": 1, "columns": [0, 2, 3]})
    write_tables(programs, doc)

    generator = np.random.default_rng(13)
    benign = generator.normal(0.0, 0.2, size=(20, 4))
    benign[:, 1] = 0.0
    udp_attack = np.tile(np.array([[0.1, 0.0, 4.0, 0.0]]), (10, 1))
    runs = np.vstack([benign, udp_attack])

    cue = extract_cue(runs, benign)
    assert cue.shape == (30,)
    if mode is CueMode.SINGLE_COLUMN:
        np.testing.assert_array_equal(cue, runs[:, 1])
    else:
        assert cue[20:].min() > cue[:20].max()
