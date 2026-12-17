from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.core.partition import traffic_groups
from fedcueguard.core.receiver import ReceiverResult, receive
from fedcueguard.experiment.compact import CompactContext, fit_proxies, panel_layout
from fedcueguard.experiment.studies.sources.mixes import Mix, Provider, Study, draw_sample
from fedcueguard.experiment.support import Sites
from fedcueguard.protocol.donor import Proxy
from fedcueguard.types import (
    Accounting,
    ByteCount,
    EnrichmentArm,
    FitMetrics,
    FloatVector,
    Repetition,
    RotationLab,
    Share,
    Switch,
    TargetSource,
)


@dataclass(frozen=True, slots=True)
class ArmFit:
    metrics: FitMetrics
    error: Share


def _checked(result: ReceiverResult, traffic: FloatVector) -> FloatVector:
    if result.source is TargetSource.PARTITION:
        return np.asarray(result.groups, dtype=np.float64)
    return traffic


def _arm_groups(
    arm: EnrichmentArm, traffic: FloatVector, local: ReceiverResult, external: ReceiverResult
) -> FloatVector:
    peer = np.asarray(external.groups, dtype=np.float64)
    majority = peer.sum() * 2 > peer.size
    match arm:
        case EnrichmentArm.TRAFFIC:
            return traffic
        case EnrichmentArm.LOCAL:
            return _checked(local, traffic)
        case EnrichmentArm.EXTERNAL:
            return _checked(external, traffic)
        case EnrichmentArm.MAJORITY:
            return _checked(external if majority else local, traffic)


def arm_cell(study: Study, provider: Provider, mix: Mix) -> dict[EnrichmentArm, ArmFit]:
    context = study.context
    lab = RotationLab(rotation=context.rotation, lab=provider.view.lab)
    sample = draw_sample(study, provider, lab, mix)
    view = sample.view
    traffic = traffic_groups(view.cue)
    donors = [provider.donor.moment] if provider.passes else []
    local = receive(view.cue, view.hosts, [view.moment], lab)
    external = receive(view.cue, view.hosts, donors, lab)
    config = study_config()
    sites = Sites((view,), (study.programs.panels_of(sample.rows),))
    layout = panel_layout(
        sites.panels,
        context.held,
        context.rotation.seed,
        Repetition(config.compact.first_layout + mix.draw % config.enrichment.repetitions),
    )
    groups = {arm: _arm_groups(arm, traffic, local, external) for arm in EnrichmentArm}
    return {
        arm: ArmFit(
            fit_proxies(
                CompactContext(context.rotation, sites, context.held, context.passed),
                layout,
                (Proxy(found, Switch(0), ByteCount(0)),),
                Accounting.EXPOSURE,
            ).fit.metrics,
            Share(np.mean(np.not_equal(found, sample.truth), dtype=np.float64).item()),
        )
        for arm, found in groups.items()
    }
