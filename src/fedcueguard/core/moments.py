import math
from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.core.cue import standardize
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    FloatMatrix,
    FloatVector,
    IntVector,
    ItemCount,
    L2Sensitivity,
    NoiseScale,
    PrivacyConstant,
    PrivacyDelta,
    PrivacyEpsilon,
    RotationLab,
    Switch,
)


@dataclass(frozen=True, slots=True)
class UploadCounts:
    positive: ItemCount
    negative: ItemCount
    groups: ItemCount
    window_cap: ItemCount


@dataclass(frozen=True, slots=True)
class PerturbationSpec:
    epsilon: PrivacyEpsilon
    delta: PrivacyDelta
    denoise: Switch


def gaussian_sigma(
    sensitivity: L2Sensitivity, epsilon: PrivacyEpsilon, delta: PrivacyDelta
) -> NoiseScale:
    if not epsilon or not sensitivity:
        return NoiseScale(0)
    return NoiseScale(
        sensitivity * math.sqrt(2 * math.log(PrivacyConstant.GAUSSIAN_NUMERATOR / delta)) / epsilon
    )


def _stream(provider: RotationLab, channel: ItemCount) -> np.random.Generator:
    rules = study_config().privacy
    seed = [
        provider.rotation.seed,
        provider.recipient_position(),
        provider.lab_position(),
        rules.stream,
        channel,
    ]
    return np.random.default_rng(np.random.SeedSequence(spawn_key=tuple(seed)))


@step
def fixed_point_moment(cue: FloatVector, hosts: FloatMatrix) -> IntVector:
    bits = study_config().teacher.fraction_bits
    unit = standardize(standardize(cue))
    moment = hosts.T @ unit / max(unit.size, 1)
    limit = 1 << (bits - 1)
    scaled = np.rint(moment * (1 << bits))
    return np.clip(scaled, -limit, limit - 1).astype(np.int64)


def perturbed_moment(
    cue: FloatVector, hosts: FloatMatrix, provider: RotationLab, spec: PerturbationSpec
) -> IntVector:
    if not spec.epsilon:
        return fixed_point_moment(cue, hosts)
    return moment_with_noise(cue, hosts, _stream(provider, ItemCount(0)), spec)


def moment_with_noise(
    cue: FloatVector, hosts: FloatMatrix, stream: np.random.Generator, spec: PerturbationSpec
) -> IntVector:
    rules = study_config().privacy
    if not spec.epsilon:
        return fixed_point_moment(cue, hosts)
    unit = np.clip(standardize(cue), -rules.cue_clip, rules.cue_clip)
    norms = np.linalg.norm(hosts, axis=1, keepdims=True)
    floor = study_config().compact.scale_floor
    scaled = hosts * np.minimum(1, rules.host_l2_clip / np.maximum(norms, floor))
    count = max(unit.size, 1)
    moment = scaled.T @ unit / count
    sensitivity = L2Sensitivity(2 * rules.cue_clip * rules.host_l2_clip / count)
    sigma = gaussian_sigma(sensitivity, spec.epsilon, spec.delta)
    noisy = moment + stream.normal(0, sigma, size=moment.shape)
    bits = study_config().teacher.fraction_bits
    limit = 1 << (bits - 1)
    return np.clip(np.rint(noisy * (1 << bits)), -limit, limit - 1).astype(np.int64)


@step
def private_moment(cue: FloatVector, hosts: FloatMatrix, provider: RotationLab) -> IntVector:
    rules = study_config().privacy
    spec = PerturbationSpec(rules.moment_epsilon, rules.delta, rules.denoise_uploads)
    return perturbed_moment(cue, hosts, provider, spec)


def perturbed_upload(
    summary: FloatMatrix, counts: UploadCounts, provider: RotationLab, spec: PerturbationSpec
) -> FloatMatrix:
    if not spec.epsilon:
        return summary
    positive_sens = math.sqrt(2 * counts.groups) / max(1, counts.positive)
    negative_sens = math.sqrt(2 * counts.groups * counts.window_cap) / max(1, counts.negative)
    sensitivity = L2Sensitivity(math.hypot(positive_sens, negative_sens))
    sigma = gaussian_sigma(sensitivity, spec.epsilon, spec.delta)
    if not sigma:
        return summary
    noisy = summary + _stream(provider, ItemCount(1)).normal(0, sigma, size=summary.shape)
    denoised = np.maximum(0, noisy - sigma) if spec.denoise else noisy
    return np.clip(denoised, 0, 1)


@step
def privatize_upload(
    summary: FloatMatrix, counts: UploadCounts, provider: RotationLab
) -> FloatMatrix:
    rules = study_config().privacy
    spec = PerturbationSpec(rules.upload_epsilon, rules.delta, rules.denoise_uploads)
    return perturbed_upload(summary, counts, provider, spec)
