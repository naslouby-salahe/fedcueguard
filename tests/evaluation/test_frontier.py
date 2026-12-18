import numpy as np
from docs.validation.bindings import conflicts
from docs.validation.horizon import carry, state
from docs.validation.specialist import variants
from docs.validation.transfer_stress import report


def test_conflicts_count_distinct_local_owners_only_once() -> None:
    a, b = "192.168.0.4", "192.168.0.5"
    events = [((a, "x"), (b, "y")), ((a, "z"), (b, "ff:ff:ff:ff:ff:ff")), ((a, "z"), (b, "z"))]
    np.testing.assert_array_equal(conflicts(events), [0, 1, 2])
    np.testing.assert_array_equal(conflicts(events[-1:]), [0])


def test_permuted_carry_never_uses_later_episodes() -> None:
    lengths = np.array([2, 1, 2])
    order = np.array([2, 0, 1])
    z = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    first = carry(z, lengths, order)
    z[2] = 999.0
    other = carry(z, lengths, order)
    np.testing.assert_allclose(first[[0, 1, 3, 4]], other[[0, 1, 3, 4]])
    np.testing.assert_allclose(first[[3, 0]], [4 / 9, 19 / 9])


def test_transport_requires_tcp_and_excludes_partial_states() -> None:
    x = np.array([[1, 0, 0], [1, 0, 1], [1, 1, 0], [0, 0, 0]])
    np.testing.assert_array_equal(state(x, ("proto_tcp", "state_S0", "state_OTH")), [1, 0, 0, 0])


def test_specialist_resets_and_margin_applies_to_all_families() -> None:
    result = variants(np.array([1.0, 9.0, 1.0]), np.array([2, 1]))["positive"]
    assert result[0] == result[2]
    lens = np.array([2, 1, 1] + [1] * 100)
    scores = np.array([1.0, 2.0, 1.5, 1.0] + [1.0] * 100)
    stats = report(scores, lens, np.array(["arp", "other_attack", "benign"]), 0.5)
    assert stats["families"] == {"arp": 0.5, "other_attack": 0}
    assert stats["coverage"] == 0.25
    assert stats["fpr"] == 0
