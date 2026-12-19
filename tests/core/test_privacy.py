import math

import numpy as np
import pytest

from fedcueguard.config import study_config
from fedcueguard.core.moments import (
    PerturbationSpec,
    UploadCounts,
    fixed_point_moment,
    gaussian_sigma,
    moment_with_noise,
    private_moment,
    privatize_upload,
)
from fedcueguard.types import (
    Architecture,
    ItemCount,
    L2Sensitivity,
    PrivacyDelta,
    PrivacyEpsilon,
    Rotation,
    RotationLab,
    Seed,
    Switch,
)
from tests.support.tables import population, settings, unknown_manifests, with_rules, write_tables


def test_gaussian_sigma_handles_zero_budget_and_matches_analytic_bound() -> None:
    delta = PrivacyDelta(1e-5)
    assert gaussian_sigma(L2Sensitivity(0.2), PrivacyEpsilon(0.0), delta) == 0.0
    assert gaussian_sigma(L2Sensitivity(0.0), PrivacyEpsilon(4.0), delta) == 0.0
    sigma = gaussian_sigma(L2Sensitivity(0.2), PrivacyEpsilon(4.0), delta)
    expected = 0.2 * math.sqrt(2.0 * math.log(1.25 / 1e-5)) / 4.0
    assert sigma == pytest.approx(expected)


def test_private_moment_matches_exact_at_zero_epsilon_and_uses_fresh_draws() -> None:
    programs = population()
    write_tables(programs, settings(programs, unknown_manifests()))
    cue = np.linspace(0.0, 1.0, 64, dtype=np.float64)
    hosts = (np.random.default_rng(7).random((64, 12)) > 0.5).astype(np.float64)
    provider = RotationLab(
        rotation=Rotation(seed=Seed(41), recipient=Architecture.ARM), lab=Architecture.MIPS
    )
    exact = fixed_point_moment(cue, hosts)
    np.testing.assert_array_equal(private_moment(cue, hosts, provider), exact)

    document = with_rules(
        settings(programs, unknown_manifests()), "privacy", {"moment_epsilon": 4.0}
    )
    write_tables(programs, document)
    noisy = private_moment(cue, hosts, provider)
    noisy_again = private_moment(cue, hosts, provider)
    limit = 1 << (study_config().teacher.fraction_bits - 1)
    assert np.all((noisy >= -limit) & (noisy <= limit - 1))
    assert not np.array_equal(noisy, exact)
    assert not np.array_equal(noisy, noisy_again)
    spec = PerturbationSpec(PrivacyEpsilon(4), PrivacyDelta(1e-5), Switch(0))
    replay = moment_with_noise(cue, hosts, np.random.default_rng(2412), spec)
    np.testing.assert_array_equal(
        replay, moment_with_noise(cue, hosts, np.random.default_rng(2412), spec)
    )


def test_privatize_upload_clips_to_unit_interval_and_denoises_background() -> None:
    programs = population()
    write_tables(programs, settings(programs, unknown_manifests()))
    summary = np.zeros((2, 64), dtype=np.float64)
    summary[:, :4] = 0.8
    counts = UploadCounts(
        positive=ItemCount(40),
        negative=ItemCount(40),
        groups=ItemCount(2),
        window_cap=ItemCount(1),
    )
    provider = RotationLab(
        rotation=Rotation(seed=Seed(41), recipient=Architecture.ARM), lab=Architecture.MIPS
    )
    np.testing.assert_array_equal(privatize_upload(summary, counts, provider), summary)

    base_privacy = {"upload_epsilon": 4.0, "denoise_uploads": 0}
    write_tables(
        programs, with_rules(settings(programs, unknown_manifests()), "privacy", base_privacy)
    )
    raw_noisy = privatize_upload(summary, counts, provider)
    assert np.all((raw_noisy >= 0.0) & (raw_noisy <= 1.0))

    denoised_privacy = {"upload_epsilon": 4.0, "denoise_uploads": 1}
    write_tables(
        programs, with_rules(settings(programs, unknown_manifests()), "privacy", denoised_privacy)
    )
    denoised = privatize_upload(summary, counts, provider)
    assert np.all((denoised >= 0.0) & (denoised <= 1.0))
    assert not np.array_equal(raw_noisy, privatize_upload(summary, counts, provider))
    assert np.count_nonzero(denoised) < denoised.size
