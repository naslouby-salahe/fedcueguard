import math

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.core.federated import (
    Fleet,
    build_fleet,
    design_matrix,
    federated_average,
    fit_design,
    local_exact,
    local_step,
    personalized,
    shared_exact,
    site_equations,
)
from fedcueguard.types import FloatMatrix, ItemCount, Panels, StepSize

COLUMNS = 5


def _panels(seed: int, programs: int) -> Panels:
    generator = np.random.default_rng(seed)
    lengths = generator.integers(1, 4, size=programs).astype(np.int64)
    windows = generator.integers(0, 6, size=(int(lengths.sum()), COLUMNS)).astype(np.float64)
    windows -= generator.integers(0, 2, size=windows.shape)
    return Panels(windows, lengths)


def _targets(panels: Panels, count: int, seed: int) -> FloatMatrix:
    return np.random.default_rng(seed).normal(size=(len(panels.lengths), count))


def _fleet(count: int = 2) -> Fleet:
    sites = [_panels(seed, 12 + 3 * seed) for seed in range(3)]
    design = fit_design(sites)
    equations = [
        site_equations(design_matrix(design, site.windows), site.lengths, _targets(site, count, 9))
        for site in sites
    ]
    return build_fleet(equations, [ItemCount(len(site.lengths)) for site in sites])


def _product(left: FloatMatrix, right: FloatMatrix) -> FloatMatrix:
    return np.asarray(left @ right, dtype=np.float64)


def _pooled(fleet: Fleet, values: FloatMatrix) -> FloatMatrix:
    return np.asarray(np.average(values, axis=0, weights=fleet.weights), dtype=np.float64)


def test_the_design_has_signed_log_indicator_cosine_and_intercept_blocks() -> None:
    sites = [_panels(seed, 10) for seed in range(3)]
    design = fit_design(sites)
    rules = study_config().matched
    found = design_matrix(design, sites[0].windows)
    assert found.shape == (len(sites[0].windows), 2 * COLUMNS + rules.cosines + 1)
    np.testing.assert_array_equal(found[:, -1], 1.0)
    np.testing.assert_allclose(
        found[:, COLUMNS : 2 * COLUMNS], (sites[0].windows > 0) / math.sqrt(COLUMNS)
    )
    centered = np.sign(sites[0].windows) * np.log1p(np.abs(sites[0].windows)) - design.mean
    z = np.clip(centered / design.deviation, -rules.clip, rules.clip)
    np.testing.assert_allclose(found[:, :COLUMNS], z / math.sqrt(COLUMNS))
    angles = np.asarray(z @ design.projection.T + design.phase, dtype=np.float64)
    cosines = np.cos(angles) / math.sqrt(rules.cosines / 2)
    np.testing.assert_allclose(found[:, 2 * COLUMNS : -1], cosines)


def test_the_projection_and_phase_are_the_seeded_draw_scaled_by_block() -> None:
    rules = study_config().matched
    design = fit_design([_panels(seed, 10) for seed in range(3)])
    generator = np.random.default_rng(rules.map_seed)
    scales = np.repeat(
        [block.scale for block in rules.blocks], [block.count for block in rules.blocks]
    )
    draw = generator.normal(size=(rules.cosines, COLUMNS)) * scales[:, np.newaxis]
    np.testing.assert_allclose(design.projection, draw / math.sqrt(COLUMNS))
    np.testing.assert_allclose(design.phase, generator.uniform(0, 2 * np.pi, rules.cosines))


def test_the_site_equations_weight_every_run_equally_inside_its_site() -> None:
    panels = _panels(1, 9)
    design = fit_design([panels])
    rows = design_matrix(design, panels.windows)
    targets = _targets(panels, 2, 4)
    found = site_equations(rows, panels.lengths, targets)
    weights = np.repeat(1 / (panels.lengths * len(panels.lengths)), panels.lengths)
    np.testing.assert_allclose(found.gram, rows.T @ (rows * weights[:, np.newaxis]))
    np.testing.assert_allclose(
        found.rhs, rows.T @ (np.repeat(targets, panels.lengths, axis=0) * weights[:, np.newaxis])
    )


def test_the_shared_solution_zeroes_the_run_count_weighted_gradient() -> None:
    fleet = _fleet()
    solution = shared_exact(fleet)
    gradient = _pooled(fleet, _product(fleet.grams, solution))
    np.testing.assert_allclose(gradient, _pooled(fleet, fleet.rhs), atol=1e-10)


def test_one_local_step_from_a_common_point_averages_to_the_pooled_gradient_step() -> None:
    fleet = _fleet()
    state = np.random.default_rng(2).normal(size=fleet.rhs.shape[1:])
    step = StepSize(0.1)
    stepped = np.average(local_step(fleet, state[np.newaxis], step), axis=0, weights=fleet.weights)
    pooled = state - step * (
        _pooled(fleet, _product(fleet.grams, state)) - _pooled(fleet, fleet.rhs)
    )
    np.testing.assert_allclose(stepped, pooled, atol=1e-12)


def test_federated_averaging_moves_toward_the_exact_shared_solution() -> None:
    fleet = _fleet()
    exact = shared_exact(fleet)
    found = federated_average(fleet)
    assert np.linalg.norm(found - exact) < np.linalg.norm(exact)


def _site(values: FloatMatrix, site: int) -> FloatMatrix:
    return np.asarray(values.take(site, axis=0), dtype=np.float64)


def test_personalization_solves_each_site_with_a_pull_toward_the_reference() -> None:
    fleet = _fleet()
    reference = shared_exact(fleet)
    penalty = study_config().matched.personal
    found = personalized(fleet, reference)
    local = local_exact(fleet)
    for site in range(len(fleet.weights)):
        regular = _site(fleet.grams, site) + penalty * np.eye(len(reference))
        expected = _site(fleet.rhs, site) + penalty * reference
        np.testing.assert_allclose(_product(regular, _site(found, site)), expected, atol=1e-10)
        left = _product(_site(fleet.grams, site), _site(local, site))
        np.testing.assert_allclose(left, _site(fleet.rhs, site), atol=1e-10)
