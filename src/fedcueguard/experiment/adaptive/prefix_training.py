from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.experiment.compact import (
    LayoutData,
    donor_variant,
    panel_layout,
)
from fedcueguard.experiment.screen import SenderReport
from fedcueguard.experiment.support import (
    Sites,
    passed_senders,
)
from fedcueguard.learning.adaptive_ferns import EpisodeMasses
from fedcueguard.learning.ferns import evidence_weights, quantize
from fedcueguard.learning.residual import (
    crossfit_traffic_probability,
    guarded_masses,
    residual_masses,
)
from fedcueguard.protocol.detector import (
    Detector,
    decode_detector,
    detector_scores,
    encode_detector,
)
from fedcueguard.protocol.donor import DonorField, proxy_groups
from fedcueguard.protocol.weighted import exchange_histograms
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    Accounting,
    ByteCount,
    CompactVariant,
    DataIntegrityError,
    FloatVector,
    GroupRule,
    ItemCount,
    Panels,
    PrefixPlan,
    ReleaseFormat,
    Repetition,
    Seed,
    Switch,
)


@dataclass(frozen=True, slots=True)
class PrefixModel:
    detector: Detector
    upload: ByteCount
    donor: ByteCount
    delivery: ByteCount


def prefix_variant(profile: ReleaseFormat) -> CompactVariant:
    if profile in (ReleaseFormat.TRAFFIC_SOFT, ReleaseFormat.TRAFFIC_SOFT_WINDOW):
        return CompactVariant(
            rule=GroupRule.TWO_MEANS, accounting=Accounting.EXPOSURE, donors=ItemCount(0)
        )
    return donor_variant()


def source_probability(
    panel: Panels, groups: FloatVector, seed: Seed, index: ItemCount
) -> FloatVector:
    return crossfit_traffic_probability(panel, groups, Seed(seed + index))


def soft_masses(panel: Panels, teachers: Sequence[Detector]) -> EpisodeMasses:
    windows = np.mean([detector_scores(model, panel.windows) for model in teachers], axis=0)
    means = np.add.reduceat(windows, np.cumsum(panel.lengths) - panel.lengths) / panel.lengths
    rules = study_config().adaptive
    z = (means - means.mean()) / max(means.std().item(), rules.var_floor)
    groups = 1 / (1 + np.exp(-2 * np.clip(z, -rules.logit_clip, rules.logit_clip)))
    return EpisodeMasses(positive=groups, negative=1 - groups)


@step
def histogram_model(
    data: LayoutData, targets: Sequence[EpisodeMasses], weighted: Switch
) -> PrefixModel:
    pooled = exchange_histograms(data.coverage, targets, weighted)
    levels = quantize(evidence_weights(pooled.summary))
    detector = decode_detector(encode_detector(Detector(data.layout, levels, None)))
    return PrefixModel(detector, pooled.size, ByteCount(0), ByteCount(0))


def _distill(
    sites: Sites, plan: PrefixPlan, data: LayoutData, targets: Sequence[EpisodeMasses]
) -> PrefixModel:
    teachers: list[Detector] = []
    upload = 0
    for index in range(study_config().compact.layouts):
        layout = panel_layout(
            sites.panels, sites.panels[0], plan.rotation.seed, Repetition(plan.layout + index)
        )
        teacher = histogram_model(layout, targets, Switch(0))
        teachers.append(teacher.detector)
        upload += teacher.upload
    delivery = sum(len(encode_detector(model)) for model in teachers) * len(sites.panels)
    masses = [soft_masses(panel, teachers) for panel in sites.panels]
    student = histogram_model(data, masses, Switch(1))
    return PrefixModel(
        student.detector, ByteCount(upload + student.upload), ByteCount(0), ByteCount(delivery)
    )


@step
def train_prefix(sites: Sites, plan: PrefixPlan, screen: SenderReport) -> PrefixModel:
    passed = frozenset(passed_senders(screen, plan.rotation))
    field = DonorField(sites.views, passed, plan.rotation)
    proxies = proxy_groups(field, prefix_variant(plan.profile), sites.panels)
    data = panel_layout(sites.panels, sites.panels[0], plan.rotation.seed, plan.layout)
    if plan.profile in (ReleaseFormat.TRAFFIC_SOFT, ReleaseFormat.TRAFFIC_SOFT_WINDOW):
        targets = [EpisodeMasses(proxy.groups, 1 - proxy.groups) for proxy in proxies]
        return _distill(sites, plan, data, targets)
    if plan.profile not in (
        ReleaseFormat.RESIDUAL,
        ReleaseFormat.RESIDUAL_WINDOW,
        ReleaseFormat.GUARDED_RESIDUAL_WINDOW,
        ReleaseFormat.GUARDED_RESIDUAL,
    ):
        raise DataIntegrityError("Expected a prefix profile")
    pairs = [
        (proxy.groups, source_probability(panel, proxy.groups, plan.rotation.seed, ItemCount(idx)))
        for idx, (panel, proxy) in enumerate(zip(sites.panels, proxies, strict=True))
    ]
    guarded = plan.profile in (
        ReleaseFormat.GUARDED_RESIDUAL,
        ReleaseFormat.GUARDED_RESIDUAL_WINDOW,
    )
    masses = guarded_masses(pairs) if guarded else [residual_masses(g, p) for g, p in pairs]
    model = histogram_model(data, masses, Switch(1))
    control = 2 * len(pairs) if guarded else 0
    return PrefixModel(
        model.detector,
        ByteCount(model.upload + control),
        ByteCount(sum(p.payload for p in proxies)),
        model.delivery,
    )
