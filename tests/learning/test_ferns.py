import numpy as np

from fedcueguard.config import study_config
from fedcueguard.learning.ferns import (
    active_columns,
    adapt_negative,
    apply_cuts,
    cyclic_layout,
    evidence_weights,
    fit_cuts,
    histogram,
    mixed_histogram,
    project,
    quantize,
    run_cells,
    score_windows,
    window_histogram,
)
from fedcueguard.types import FeatureCut, MixtureShare, Repetition, Seed, Share
from tests.support.tables import population, settings, true_manifests, with_rules, write_tables


def _cells(bits: int) -> None:
    programs = population()
    document = settings(programs, true_manifests(programs))
    write_tables(programs, with_rules(document, "compact", {"cell_bits": bits}))


def test_projection_packs_only_positive_values_into_the_bits_of_each_group() -> None:
    windows = np.array([[0.0, 3.0], [1.0, 1.0], [-1.0, 2.0]])
    layout = np.array([[0, 1], [1, 0]])
    np.testing.assert_array_equal(project(windows, layout), [[2, 1], [3, 3], [2, 1]])


def test_a_column_enters_the_layout_only_when_it_takes_both_values_across_the_sites() -> None:
    first = np.array([[1.0, 1.0, 0.0, 0.0], [2.0, 3.0, 0.0, 0.0]])
    second = np.array([[1.0, -1.0, 0.0, 0.0]])
    assert active_columns([first, second]).tolist() == [1]


def test_the_layout_is_three_cycles_each_shifted_over_one_random_order() -> None:
    layout = cyclic_layout(np.arange(5) + 10, Seed(41), Repetition(5))
    compact = study_config().compact
    assert layout.shape == (compact.cell_bits, compact.cycles * 5)
    first = layout[:, :5]
    for shift in range(compact.cell_bits):
        np.testing.assert_array_equal(np.roll(first[0, :], shift), first[shift, :])
    np.testing.assert_array_equal(np.sort(first[0, :]), np.arange(5) + 10)
    again = cyclic_layout(np.arange(5) + 10, Seed(41), Repetition(5))
    other = cyclic_layout(np.arange(5) + 10, Seed(42), Repetition(5))
    np.testing.assert_array_equal(layout, again)
    assert not np.array_equal(layout, other)


def test_distinct_run_charge_and_fractional_positive_mass() -> None:
    _cells(1)
    codes = np.array([[0], [1], [1], [0], [1], [0]], dtype=np.int64)
    coverage = run_cells(codes, np.array([3, 2, 1]))
    result = histogram(coverage, np.array([1.0, 0.0, 0.0]))
    np.testing.assert_allclose(result, [[1 / 3, 2 / 3], [1.0, 0.5]])


def test_a_group_without_one_class_yields_zero_evidence_for_that_class() -> None:
    _cells(1)
    coverage = run_cells(np.array([[0], [1]], dtype=np.int64), np.array([1, 1]))
    np.testing.assert_allclose(histogram(coverage, np.ones(2)), [[0.5, 0.5], [0.0, 0.0]])
    np.testing.assert_allclose(histogram(coverage, np.zeros(2)), [[0.0, 0.0], [0.5, 0.5]])


def test_evidence_is_the_smoothed_log_ratio_in_single_precision() -> None:
    weights = evidence_weights(np.array([[0.5, 0.0], [0.0, 0.25]]))
    expected = np.log((np.array([0.5, 0.0]) + 0.001) / (np.array([0.0, 0.25]) + 0.001))
    np.testing.assert_array_equal(weights, expected.astype(np.float32).astype(np.float64))


def test_quantization_rounds_to_the_nearest_step_of_the_largest_weight() -> None:
    weights = np.array([0.0, 1.27, -1.27, 0.504])
    levels = quantize(weights)
    assert levels.codes.tolist() == [0, 127, -127, 50]
    np.testing.assert_array_equal(levels.values(), levels.codes.astype(np.float32) * levels.scale)


def test_an_all_zero_vector_quantizes_to_scale_zero() -> None:
    levels = quantize(np.zeros(3))
    assert levels.scale == 0
    assert levels.values().tolist() == [0, 0, 0]


def test_a_window_scores_as_the_mean_evidence_of_its_cells() -> None:
    weights = np.array([1.0, 2.0, 4.0, 8.0])
    np.testing.assert_allclose(score_windows(np.array([[0, 2], [1, 3]]), weights), [2.5, 5.0])


def test_window_accounting_charges_every_negative_window_instead_of_one_per_run() -> None:
    _cells(1)
    codes = np.array([[0], [1], [1], [0], [1], [0]], dtype=np.int64)
    coverage = run_cells(codes, np.array([3, 2, 1]))
    result = window_histogram(coverage, np.array([1.0, 0.0, 0.0]))
    np.testing.assert_allclose(result, [[1 / 3, 2 / 3], [0.75, 0.25]])


def test_unoccupied_cells_do_not_allocate_dense_run_columns() -> None:
    ids = np.array([[0, 65], [0, 65], [3, 65]])
    coverage = run_cells(ids, np.array([1, 2]))
    assert coverage.share.shape == (2, 3)
    result = histogram(coverage, np.array([0.0, 1.0]))
    assert result.shape == (2, 128)
    np.testing.assert_allclose(result[:, [0, 3, 65]], [[0.5, 0.5, 1], [1, 0, 1]])


def test_adapt_negative_blends_local_benign_occupancy_without_changing_positives() -> None:
    _cells(1)
    summary = np.array([[0.8, 0.2], [0.4, 0.1]])
    calibration = run_cells(np.array([[0], [0], [1]], dtype=np.int64), np.array([2, 1]))
    np.testing.assert_array_equal(adapt_negative(summary, calibration, Share(0.0)), summary)
    adapted = adapt_negative(summary, calibration, Share(0.5))
    np.testing.assert_allclose(adapted[0, :], [0.8, 0.2])
    np.testing.assert_allclose(adapted[1, :], [0.5 * 0.4 + 0.5 * 0.5, 0.5 * 0.1 + 0.5 * 0.5])


def test_mixed_histogram_interpolates_exposure_and_window_negative_mass() -> None:
    _cells(1)
    codes = np.array([[0], [1], [1], [0], [1], [0]], dtype=np.int64)
    coverage = run_cells(codes, np.array([3, 2, 1]))
    groups = np.array([1.0, 0.0, 0.0])
    np.testing.assert_allclose(
        mixed_histogram(coverage, groups, MixtureShare(1.0)), histogram(coverage, groups)
    )
    np.testing.assert_allclose(
        mixed_histogram(coverage, groups, MixtureShare(0.0)), window_histogram(coverage, groups)
    )
    half = mixed_histogram(coverage, groups, MixtureShare(0.5))
    np.testing.assert_allclose(
        half, 0.5 * histogram(coverage, groups) + 0.5 * window_histogram(coverage, groups)
    )


def test_project_with_cuts_supports_positive_median_and_quartile_indicators() -> None:
    windows = np.array([[0.0, 4.0], [1.0, 1.0], [3.0, 2.0], [5.0, 0.0]])
    cuts = apply_cuts(windows, fit_cuts([windows], FeatureCut.MEDIAN))
    assert cuts.shape[1] == 2
    layout = cyclic_layout(np.array([0, 1]), Seed(41), Repetition(5))
    codes_pos = project(
        apply_cuts(windows, fit_cuts([windows], FeatureCut.POSITIVE)).astype(np.float64), layout
    )
    np.testing.assert_array_equal(codes_pos, project(windows, layout))
    q_cuts = apply_cuts(windows, fit_cuts([windows], FeatureCut.QUARTILES))
    assert q_cuts.shape[1] == 4
