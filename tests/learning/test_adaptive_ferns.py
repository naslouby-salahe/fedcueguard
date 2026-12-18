import numpy as np

from fedcueguard.learning.adaptive_ferns import (
    AdaptiveTest,
    DiscoverySpec,
    boosted_episode_weights,
    discover_with_cost,
    disjoint_local_adapt,
    evaluate_oof_utility,
    invariant_pooled_summary,
    masses_from_groups,
    project_tests,
    reference_masses,
)
from fedcueguard.learning.ferns import cell_ids, cycles_layout, run_cells
from fedcueguard.protocol.detector import decode_upload_precision, encode_upload_precision
from fedcueguard.types import (
    ColumnIndex,
    CycleCount,
    ItemCount,
    Panels,
    Repetition,
    Seed,
    Share,
    StabilityPenalty,
    Switch,
    ThresholdValue,
    UploadPrecision,
)
from tests.support.tables import population, settings, unknown_manifests, write_tables


def _make_site_panel(seed: int, *, always_positive: bool = False) -> tuple[Panels, np.ndarray]:
    rng = np.random.default_rng(seed)
    n_ep = 40
    win_per_ep = 4
    n_win = n_ep * win_per_ep
    windows = np.zeros((n_win, 6), dtype=np.float64)
    groups = np.zeros(n_ep, dtype=np.float64)
    groups[n_ep // 2 :] = 1.0
    for ep in range(n_ep):
        sl = slice(ep * win_per_ep, (ep + 1) * win_per_ep)
        if ep >= n_ep // 2:
            windows[sl, 0] = rng.uniform(5.0, 15.0, size=win_per_ep)
            windows[sl, 1] = 1.0
        else:
            windows[sl, 0] = rng.uniform(0.1, 1.0, size=win_per_ep)
        if always_positive:
            windows[sl, 2] = (
                rng.uniform(10.0, 20.0, size=win_per_ep)
                if ep >= n_ep // 2
                else rng.uniform(0.5, 2.0, size=win_per_ep)
            )
            windows[sl, 3:] = rng.uniform(0.1, 1.0, size=(win_per_ep, 3))
    lengths = np.full(n_ep, win_per_ep, dtype=np.int64)
    return Panels(windows, lengths), groups


def test_discover_adaptive_tests_recovers_continuous_and_respects_budget() -> None:
    programs = population()
    write_tables(programs, settings(programs, unknown_manifests()))
    p0, g0 = _make_site_panel(11, always_positive=True)
    p1, g1 = _make_site_panel(12, always_positive=True)
    spec = DiscoverySpec(ItemCount(6), ItemCount(2), StabilityPenalty(0.3), Switch(0))
    tests = discover_with_cost(
        [p0, p1], [masses_from_groups(g0), masses_from_groups(g1)], spec, Switch(0)
    ).tests
    assert 2 <= len(tests) <= 6
    assert any(test.threshold > 0.0 for test in tests)
    layout = cycles_layout(
        np.arange(len(tests), dtype=np.int64), Seed(41), Repetition(5), CycleCount(1)
    )
    codes = project_tests(p0.windows, tests, layout)
    assert codes.shape == (len(p0.windows), len(layout.T))


def test_invariant_pooled_summary_boost_and_oof_utility_gate() -> None:
    programs = population()
    write_tables(programs, settings(programs, unknown_manifests()))
    p0, g0 = _make_site_panel(21, always_positive=False)
    p1, g1 = _make_site_panel(22, always_positive=False)
    tests = (
        AdaptiveTest(column=ColumnIndex(0), threshold=ThresholdValue(2.0)),
        AdaptiveTest(column=ColumnIndex(1), threshold=ThresholdValue(0.0)),
        AdaptiveTest(column=ColumnIndex(2), threshold=ThresholdValue(0.0)),
        AdaptiveTest(column=ColumnIndex(3), threshold=ThresholdValue(0.0)),
        AdaptiveTest(column=ColumnIndex(4), threshold=ThresholdValue(0.0)),
        AdaptiveTest(column=ColumnIndex(5), threshold=ThresholdValue(0.0)),
    )
    layout = cycles_layout(
        np.arange(len(tests), dtype=np.int64), Seed(41), Repetition(5), CycleCount(1)
    )
    cov0 = run_cells(cell_ids(project_tests(p0.windows, tests, layout)), p0.lengths)
    cov1 = run_cells(cell_ids(project_tests(p1.windows, tests, layout)), p1.lengths)
    upload_first = encode_upload_precision(cov0.summarize(g0, cov0.seen), UploadPrecision.UINT8)
    upload_second = encode_upload_precision(
        cov1.summarize(np.zeros_like(g1), cov1.seen), UploadPrecision.UINT8
    )
    decoded = [
        decode_upload_precision(upload_first, cov0.cells, UploadPrecision.UINT8),
        decode_upload_precision(upload_second, cov1.cells, UploadPrecision.UINT8),
    ]
    mean_only = invariant_pooled_summary(decoded, Share(0.0))
    worst_mix = invariant_pooled_summary(decoded, Share(0.5))
    assert np.sum(worst_mix[1, :], dtype=np.float64) >= np.sum(mean_only[1, :], dtype=np.float64)

    weights = boosted_episode_weights(p0, masses_from_groups(g0), np.zeros(len(p0.windows)))
    assert weights.shape == g0.shape
    assert np.all(weights > 0.0)

    noisy_host = np.ones_like(g0)
    noisy_host[::2] = 0.0
    selected = evaluate_oof_utility(p0, noisy_host, g0, Seed(41))
    np.testing.assert_array_equal(selected, g0)
    accepted = evaluate_oof_utility(p0, g0, g0, Seed(41))
    np.testing.assert_array_equal(accepted, g0)


def test_disjoint_local_adapt_splits_chronologically_when_supported() -> None:
    programs = population()
    write_tables(programs, settings(programs, unknown_manifests()))
    rng = np.random.default_rng(9)
    cal = Panels(rng.uniform(0.0, 2.0, size=(100 * 4, 6)), np.full(100, 4, dtype=np.int64))
    tests = tuple(
        AdaptiveTest(column=ColumnIndex(i), threshold=ThresholdValue(0.5)) for i in range(6)
    )
    layout = cycles_layout(np.arange(6, dtype=np.int64), Seed(41), Repetition(5), CycleCount(1))
    summary = np.full((2, len(layout.T) * 64), 0.1, dtype=np.float64)
    adapted, remaining = disjoint_local_adapt(summary, cal, tests, layout)
    assert len(remaining.lengths) >= 59
    assert len(remaining.lengths) < len(cal.lengths)
    assert not np.array_equal(adapted[1, :], summary[1, :])


def test_reference_masses_anchor_known_benign_episodes_as_the_only_negatives() -> None:
    groups = np.array([1.0, 0.0, 1.0, 0.0])
    reference = np.array([False, False, True, True])
    anchored = reference_masses(groups, reference)
    np.testing.assert_array_equal(anchored.positive, [1.0, 0.0, 0.0, 0.0])
    np.testing.assert_array_equal(anchored.negative, [0.0, 0.0, 1.0, 1.0])
    plain = masses_from_groups(groups)
    np.testing.assert_array_equal(plain.positive + plain.negative, np.ones(4))


def test_base_presence_test_uses_one_slot_per_column() -> None:
    rng = np.random.default_rng(41)
    windows = rng.uniform(0.1, 2.0, size=(80, 16))
    windows[::4, :] = 0
    groups = np.repeat([0.0, 1.0], 40)
    windows[40:, 0] *= 10
    panel = Panels(windows, np.ones(80, dtype=np.int64))
    spec = DiscoverySpec(ItemCount(31), ItemCount(2), StabilityPenalty(0.0), Switch(1))
    result = discover_with_cost([panel], [masses_from_groups(groups)], spec, Switch(0))
    for col in range(16):
        cuts = [test.threshold for test in result.tests if test.column == col]
        assert 0 in cuts
        assert len(cuts) <= 2
    assert result.uplink > 0
    assert result.downlink > 0
