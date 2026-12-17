from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitManifest, SplitReport
from fedcueguard.evaluation.studies.extensions.profiles import (
    ProfileObservation,
    ProfileReport,
    summarize_profiles,
)
from fedcueguard.experiment.compact import CompactContext, donor_variant, rotation_context
from fedcueguard.experiment.screen import SenderReport
from fedcueguard.experiment.support import (
    measure,
    passed_senders,
    peer_proxy_maxima,
    rotation_support,
)
from fedcueguard.learning.ferns import (
    Coverage,
    active_columns,
    apply_cuts,
    cell_ids,
    cycles_layout,
    evidence_weights,
    fit_cuts,
    histogram,
    mixed_histogram,
    project,
    quantize,
    run_cells,
    score_windows,
)
from fedcueguard.learning.lookup import fit_lookup, lookup_wire_bytes, score_lookup
from fedcueguard.protocol.detector import (
    Detector,
    aggregate_uploads_precision,
    decode_detector_cycles,
    detector_scores,
    encode_detector,
    encode_upload_precision,
)
from fedcueguard.protocol.donor import DonorField, Proxy, proxy_groups
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    ByteCount,
    CycleCount,
    FeatureCut,
    FloatMatrix,
    FloatVector,
    ItemCount,
    MixtureShare,
    ProfileKind,
    Repetition,
    Switch,
    UploadPrecision,
    VariantLabel,
)


@dataclass(frozen=True, slots=True)
class _ProfileSpec:
    kind: ProfileKind
    label: VariantLabel
    cycles: CycleCount
    precision: UploadPrecision
    mixture: MixtureShare
    cut: FeatureCut


def _site_summary(coverage: Coverage, groups: FloatVector, mixture: MixtureShare) -> FloatMatrix:
    if mixture == 1:
        return histogram(coverage, groups)
    return mixed_histogram(coverage, groups, mixture)


def _profile_grid() -> tuple[_ProfileSpec, ...]:
    rules = study_config().profiles
    compact = study_config().compact
    base_cycles = compact.cycles
    base_prec = compact.upload_precision
    specs: list[_ProfileSpec] = [
        _ProfileSpec(
            ProfileKind.COMPACT_CYCLES,
            VariantLabel(f"compact_{cycles}c"),
            cycles,
            base_prec,
            MixtureShare(1.0),
            FeatureCut.POSITIVE,
        )
        for cycles in rules.cycles
    ]
    specs.extend(
        _ProfileSpec(
            ProfileKind.UPLOAD_PRECISION,
            VariantLabel(f"upload_{precision}"),
            base_cycles,
            precision,
            MixtureShare(1.0),
            FeatureCut.POSITIVE,
        )
        for precision in rules.precisions
    )
    specs.append(
        _ProfileSpec(
            ProfileKind.LOOKUP_39BIT,
            VariantLabel(ProfileKind.LOOKUP_39BIT),
            base_cycles,
            base_prec,
            MixtureShare(1.0),
            FeatureCut.POSITIVE,
        )
    )
    specs.extend(
        _ProfileSpec(
            ProfileKind.NEGATIVE_MIXTURE,
            VariantLabel(f"mixture_{mix}"),
            base_cycles,
            base_prec,
            mix,
            FeatureCut.POSITIVE,
        )
        for mix in rules.mixtures
    )
    specs.extend(
        _ProfileSpec(
            ProfileKind.FEATURE_CUT,
            VariantLabel(f"cut_{cut}"),
            base_cycles,
            base_prec,
            MixtureShare(1.0),
            cut,
        )
        for cut in rules.cuts
    )
    return tuple(specs)


@dataclass(frozen=True, slots=True)
class _ScoredProfile:
    scores: FloatVector
    peers: tuple[FloatVector, ...]
    detector_bytes: ByteCount
    upload_bytes: ByteCount


def _score_compact(
    context: CompactContext, proxies: tuple[Proxy, ...], spec: _ProfileSpec
) -> _ScoredProfile:
    cuts = fit_cuts([p.windows for p in context.sites.panels], spec.cut)
    sites = [apply_cuts(p.windows, cuts).astype(np.float64) for p in context.sites.panels]
    active = active_columns(sites)
    layout = cycles_layout(
        active,
        context.rotation.seed,
        Repetition(study_config().compact.first_layout),
        spec.cycles,
    )
    coverage = tuple(
        run_cells(cell_ids(project(site, layout)), panel.lengths)
        for panel, site in zip(context.sites.panels, sites, strict=True)
    )
    groups = [proxy.groups for proxy in proxies]
    uploads = [
        encode_upload_precision(_site_summary(cov, group, spec.mixture), spec.precision)
        for cov, group in zip(coverage, groups, strict=True)
    ]
    pooled = aggregate_uploads_precision(uploads, coverage[0].cells, spec.precision)
    levels = quantize(evidence_weights(pooled))
    scored_windows = context.held.windows
    if spec.cut is FeatureCut.POSITIVE:
        encoded = encode_detector(Detector(layout, levels, None))
        scores = detector_scores(decode_detector_cycles(encoded, spec.cycles), scored_windows)
        det_bytes = ByteCount(len(encoded))
        peers = peer_proxy_maxima(context.sites.panels, groups, layout, levels)
    else:
        ids = cell_ids(project(apply_cuts(scored_windows, cuts).astype(np.float64), layout))
        scores = score_windows(ids, levels.values())
        det_bytes = ByteCount(len(encode_detector(Detector(layout, levels, None))) + cuts.nbytes)
        peers = ()
    return _ScoredProfile(scores, peers, det_bytes, ByteCount(sum(len(item) for item in uploads)))


def _observe(
    context: CompactContext,
    proxies: tuple[Proxy, ...],
    supported: Switch,
    spec: _ProfileSpec,
) -> ProfileObservation:
    if spec.kind is ProfileKind.LOOKUP_39BIT:
        model = fit_lookup(context.sites.panels, [proxy.groups for proxy in proxies])
        scores = score_lookup(model, context.held.windows)
        upload_bytes, det_bytes = lookup_wire_bytes(model, context.sites.panels)
        peers: tuple[FloatVector, ...] = ()
    else:
        fitted = _score_compact(context, proxies, spec)
        scores = fitted.scores
        peers = fitted.peers
        det_bytes = fitted.detector_bytes
        upload_bytes = fitted.upload_bytes
    metrics, _ = measure(context.held, scores, peers)
    return ProfileObservation(
        rotation=context.rotation,
        supported=supported,
        kind=spec.kind,
        label=spec.label,
        metrics=metrics,
        detector_bytes=det_bytes,
        upload_bytes=upload_bytes,
    )


def _evaluate_rotation(
    programs: Programs, screen: SenderReport, manifest: SplitManifest
) -> list[ProfileObservation]:
    supported = rotation_support(programs, manifest).supported
    passed = frozenset(passed_senders(screen, manifest.rotation))
    context = rotation_context(programs, manifest, passed)
    field = DonorField(context.sites.views, passed, manifest.rotation)
    proxies = proxy_groups(field, donor_variant(), context.sites.panels)
    return [_observe(context, proxies, supported, spec) for spec in _profile_grid()]


@step
def evaluate_profiles(
    programs: Programs, splits: SplitReport, screen: SenderReport
) -> ProfileReport:
    observations: list[ProfileObservation] = []
    for manifest in splits.manifests:
        observations.extend(_evaluate_rotation(programs, screen, manifest))
    base_label = VariantLabel(f"compact_{study_config().compact.cycles}c")
    return summarize_profiles(ItemCount(len(splits.manifests)), observations, base_label)
