import math
from dataclasses import dataclass
from statistics import fmean

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.core.moments import (
    PerturbationSpec,
    UploadCounts,
    gaussian_sigma,
    perturbed_moment,
    perturbed_upload,
)
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.evaluation.studies.extensions.perturbations import (
    PerturbationReport,
    PerturbationRow,
)
from fedcueguard.experiment.compact import donor_variant, layout_data, rotation_context
from fedcueguard.experiment.screen import SenderReport
from fedcueguard.experiment.support import (
    measure,
    passed_senders,
    peer_proxy_maxima,
    rotation_support,
)
from fedcueguard.learning.ferns import evidence_weights, histogram, quantize, score_windows
from fedcueguard.protocol.detector import aggregate_uploads, encode_upload
from fedcueguard.protocol.donor import DonorField, SiteView, proxy_groups
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    ItemCount,
    L2Sensitivity,
    Membership,
    Metric,
    NoiseScale,
    OperatingPoint,
    Repetition,
    RotationLab,
    Share,
    Switch,
    UploadBytes,
)


@dataclass(frozen=True, slots=True)
class _RotationPerturbation:
    moment_sigma: NoiseScale
    upload_sigma: NoiseScale
    matched: Share
    tail: Share
    false_alerts: Share


def _rotation_perturbation(
    programs: Programs, manifest: SplitManifest, screen: SenderReport, spec: PerturbationSpec
) -> _RotationPerturbation:
    rules = study_config()
    passed = frozenset(passed_senders(screen, manifest.rotation))
    context = rotation_context(programs, manifest, passed)
    data = layout_data(context, Repetition(rules.compact.first_layout))
    noisy_views = tuple(
        SiteView(
            view.lab,
            view.cue,
            view.hosts,
            perturbed_moment(
                view.cue, view.hosts, RotationLab(rotation=manifest.rotation, lab=view.lab), spec
            ),
        )
        for view in context.sites.views
    )
    proxies = proxy_groups(
        DonorField(noisy_views, passed, manifest.rotation), donor_variant(), context.sites.panels
    )
    groups = [proxy.groups for proxy in proxies]
    groups_count = ItemCount(data.coverage[0].cells >> rules.compact.cell_bits)
    uploads: list[UploadBytes] = []
    moment_sigmas: list[NoiseScale] = []
    upload_sigmas: list[NoiseScale] = []
    for view, coverage, group in zip(noisy_views, data.coverage, groups, strict=True):
        provider = RotationLab(rotation=manifest.rotation, lab=view.lab)
        pos = ItemCount(np.greater(group, Membership.UNDECIDED).sum(dtype=np.int64).item())
        neg = ItemCount(group.size - pos)
        counts = UploadCounts(pos, neg, groups_count, ItemCount(rules.contract.windows_per_program))
        uploads.append(
            encode_upload(perturbed_upload(histogram(coverage, group), counts, provider, spec))
        )
        m_sens = L2Sensitivity(
            2 * rules.privacy.cue_clip * rules.privacy.host_l2_clip / max(1, len(view.cue))
        )
        u_sens = L2Sensitivity(
            math.hypot(
                math.sqrt(2 * groups_count) / max(1, pos),
                math.sqrt(2 * groups_count * counts.window_cap) / max(1, neg),
            )
        )
        moment_sigmas.append(gaussian_sigma(m_sens, spec.epsilon, spec.delta))
        upload_sigmas.append(gaussian_sigma(u_sens, spec.epsilon, spec.delta))
    levels = quantize(evidence_weights(aggregate_uploads(uploads, data.coverage[0].cells)))
    scores = score_windows(data.scored, levels.values())
    metrics, _ = measure(
        context.held, scores, peer_proxy_maxima(context.sites.panels, groups, data.layout, levels)
    )
    matched = metrics[OperatingPoint.RANKING][Metric.MATCHED_COVERAGE]
    tail = metrics[OperatingPoint.POPULATION_TAIL][Metric.COVERAGE]
    fpr = metrics[OperatingPoint.POPULATION_TAIL][Metric.FALSE_ALERTS]
    return _RotationPerturbation(
        moment_sigma=NoiseScale(fmean(moment_sigmas)),
        upload_sigma=NoiseScale(fmean(upload_sigmas)),
        matched=Share(0.0) if matched is None else matched,
        tail=Share(0.0) if tail is None else tail,
        false_alerts=Share(0.0) if fpr is None else fpr,
    )


def _sweep_row(
    programs: Programs, splits: SplitReport, screen: SenderReport, spec: PerturbationSpec
) -> PerturbationRow:
    rows = [
        _rotation_perturbation(programs, manifest, screen, spec)
        for manifest in splits.manifests
        if rotation_support(programs, manifest).supported
    ]
    if not rows:
        zero_sigma = NoiseScale(0.0)
        zero_share = Share(0.0)
        return PerturbationRow(
            epsilon=spec.epsilon,
            denoise=spec.denoise,
            moment_sigma=zero_sigma,
            upload_sigma=zero_sigma,
            matched_coverage=zero_share,
            tail_coverage=zero_share,
            false_alerts=zero_share,
        )
    return PerturbationRow(
        epsilon=spec.epsilon,
        denoise=spec.denoise,
        moment_sigma=NoiseScale(fmean(row.moment_sigma for row in rows)),
        upload_sigma=NoiseScale(fmean(row.upload_sigma for row in rows)),
        matched_coverage=Share(fmean(row.matched for row in rows)),
        tail_coverage=Share(fmean(row.tail for row in rows)),
        false_alerts=Share(fmean(row.false_alerts for row in rows)),
    )


@step
def evaluate_perturbations(
    programs: Programs, splits: SplitReport, screen: SenderReport
) -> PerturbationReport:
    rules = study_config().perturbations
    specs = [
        PerturbationSpec(epsilon=eps, delta=rules.delta, denoise=Switch(denoise))
        for eps in rules.epsilons
        for denoise in rules.denoise
    ]
    rows = tuple(_sweep_row(programs, splits, screen, spec) for spec in specs)
    return PerturbationReport(
        rotations=ItemCount(len(splits.manifests)), delta=rules.delta, rows=rows
    )
