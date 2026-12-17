from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.core.cue import extract_cue_mode
from fedcueguard.core.moments import fixed_point_moment
from fedcueguard.core.partition import program_means, traffic_groups
from fedcueguard.core.sender import screen_sender
from fedcueguard.datasets.external.loader import load_external_dataset
from fedcueguard.datasets.external.parsing import slice_site_panels
from fedcueguard.evaluation.studies.extensions.external import (
    ExternalKey,
    ExternalReport,
    ExternalSplit,
    aggregate_rows,
)
from fedcueguard.experiment.compact import (
    CrossSiteCompactSpec,
    cross_site_compact_scores,
    donor_variant,
)
from fedcueguard.experiment.studies.forests import (
    CrossSiteForestSpec,
    cross_site_forest_scores,
)
from fedcueguard.experiment.support import measure_panels
from fedcueguard.protocol.donor import DonorField, SiteView, proxy_groups
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    Accounting,
    Architecture,
    BoolVector,
    ColumnIndex,
    CueMode,
    CycleCount,
    DataIntegrityError,
    ExternalCohort,
    ExternalDataset,
    ExternalModelName,
    ExternalSite,
    FitMetrics,
    FloatVector,
    ItemCount,
    Panels,
    PermutationStatus,
    Rotation,
    RotationLab,
    Seed,
    Supervision,
    TonColumn,
    TrafficBucket,
    UploadPrecision,
)


@dataclass(frozen=True, slots=True)
class _ModelConfig:
    model: ExternalModelName
    cycles: CycleCount
    precision: UploadPrecision
    accounting: Accounting | None


@dataclass(frozen=True, slots=True)
class _LosoSiteData:
    cohort: ExternalCohort
    train_sites: Sequence[ExternalSite]
    train_panels: list[Panels]
    ben_refs: list[np.ndarray]
    test_panel: Panels
    cal_panel: Panels
    all_windows: np.ndarray
    test_ben: BoolVector
    seed: Seed
    rec_arch: Architecture


def cue_columns(cohort: ExternalCohort, mode: CueMode) -> tuple[ColumnIndex, ...]:
    rules = study_config()
    if cohort.dataset is ExternalDataset.TON_IOT and TonColumn.CONN_UNESTABLISHED in cohort.columns:
        selected = (
            TonColumn.CONN_UNESTABLISHED,
            TonColumn.DURATION,
            TonColumn.SRC_BYTES,
            TonColumn.DST_BYTES,
            TonColumn.MISSED_BYTES,
            TonColumn.SRC_PKTS,
            TonColumn.SRC_IP_BYTES,
            TonColumn.DST_PKTS,
            TonColumn.DST_IP_BYTES,
            TonColumn.STATE_S0,
        )
        return tuple(ColumnIndex(cohort.columns.index(name)) for name in selected)
    indices = (rules.cue.column,) if mode is CueMode.SINGLE_COLUMN else rules.cue.columns
    names = [rules.contract.network_columns[i] for i in indices]
    return tuple(ColumnIndex(cohort.columns.index(name)) for name in names)


def _cross_site_models() -> tuple[_ModelConfig, ...]:
    rules = study_config()
    return (
        _ModelConfig(
            ExternalModelName.COMPACT_THREE_CYCLE_FLOAT32,
            rules.compact.cycles,
            UploadPrecision.FLOAT32,
            Accounting.EXPOSURE,
        ),
        _ModelConfig(
            ExternalModelName.COMPACT_TWO_CYCLE_UINT8,
            rules.edge.secondary_cycles,
            UploadPrecision.UINT8,
            Accounting.EXPOSURE,
        ),
        _ModelConfig(
            ExternalModelName.COMPACT_THREE_CYCLE_WINDOW,
            rules.compact.cycles,
            UploadPrecision.FLOAT32,
            Accounting.WINDOW,
        ),
        _ModelConfig(
            ExternalModelName.FOREST_SMALL_PAIR,
            rules.compact.cycles,
            UploadPrecision.FLOAT32,
            None,
        ),
        _ModelConfig(
            ExternalModelName.FOREST_FULL_DONOR,
            rules.compact.cycles,
            UploadPrecision.FLOAT32,
            None,
        ),
    )


def _score_loso_model(
    loso: _LosoSiteData,
    groups: list[np.ndarray],
    cfg: _ModelConfig,
) -> FitMetrics:
    if cfg.accounting is not None:
        spec = CrossSiteCompactSpec(loso.seed, cfg.cycles, cfg.precision, cfg.accounting)
        scores = cross_site_compact_scores(loso.train_panels, groups, loso.all_windows, spec)
    else:
        leaves = (
            study_config().profiles.small_leaves
            if cfg.model is ExternalModelName.FOREST_SMALL_PAIR
            else None
        )
        scores = cross_site_forest_scores(
            loso.train_panels,
            groups,
            loso.all_windows,
            CrossSiteForestSpec(Rotation(seed=loso.seed, recipient=loso.rec_arch), leaves),
        )
    return measure_panels(loso.test_panel, loso.cal_panel, scores, loso.test_ben)


def _train_panel_refs(
    train_sites: Sequence[ExternalSite],
) -> tuple[list[Panels], list[np.ndarray]]:
    train_panels = [site.panels for site in train_sites]
    ref_cap = study_config().external.reference_cap
    ben_refs = [
        program_means(site.panels)[
            [i for i, bucket in enumerate(site.buckets) if bucket is TrafficBucket.BENIGN][:ref_cap]
        ]
        for site in train_sites
    ]
    return train_panels, ben_refs


def _build_loso_site(cohort: ExternalCohort, rec_pos: ItemCount) -> _LosoSiteData:
    recipient = cohort.sites[rec_pos]
    benign_idx = [
        ItemCount(i) for i, b in enumerate(recipient.buckets) if b is TrafficBucket.BENIGN
    ]
    attack_idx = [
        ItemCount(i) for i, b in enumerate(recipient.buckets) if b is not TrafficBucket.BENIGN
    ]
    mid = max(1, len(benign_idx) // 2)
    cal_panel = slice_site_panels(recipient, benign_idx[:mid])
    test_idx = sorted([*benign_idx[mid:], *attack_idx])
    test_panel = slice_site_panels(recipient, test_idx)
    test_ben: BoolVector = np.array(
        [recipient.buckets[i] is TrafficBucket.BENIGN for i in test_idx], dtype=np.bool_
    )
    train_sites = [site for idx, site in enumerate(cohort.sites) if idx != rec_pos]
    train_panels, ben_refs = _train_panel_refs(train_sites)
    return _LosoSiteData(
        cohort=cohort,
        train_sites=train_sites,
        train_panels=train_panels,
        ben_refs=ben_refs,
        test_panel=test_panel,
        cal_panel=cal_panel,
        all_windows=np.vstack([test_panel.windows, cal_panel.windows]),
        test_ben=test_ben,
        seed=Seed(study_config().edge.rotations[0].seed + rec_pos),
        rec_arch=list(Architecture)[rec_pos % len(Architecture)],
    )


def _build_ciciomt_site(cohort: ExternalCohort, cal_panel: Panels) -> _LosoSiteData:
    test_site = cohort.sites[0]
    train_panels, ben_refs = _train_panel_refs(cohort.sites[1:])
    test_ben: BoolVector = np.array(
        [bucket is TrafficBucket.BENIGN for bucket in test_site.buckets], dtype=np.bool_
    )
    return _LosoSiteData(
        cohort=cohort,
        train_sites=cohort.sites[1:],
        train_panels=train_panels,
        ben_refs=ben_refs,
        test_panel=test_site.panels,
        cal_panel=cal_panel,
        all_windows=np.vstack([test_site.panels.windows, cal_panel.windows]),
        test_ben=test_ben,
        seed=Seed(study_config().edge.rotations[0].seed),
        rec_arch=Architecture.X86,
    )


@dataclass(frozen=True, slots=True)
class _Transfer:
    groups: list[FloatVector]
    accepted: ItemCount
    cost: ItemCount


def _host_groups(loso: _LosoSiteData, cues: Sequence[FloatVector]) -> _Transfer:
    rotation = Rotation(seed=loso.seed, recipient=loso.rec_arch)
    labs = [lab for lab in Architecture if lab is not loso.rec_arch]
    views: list[SiteView] = []
    for lab, site, cue in zip(labs, loso.train_sites, cues, strict=True):
        if site.hosts is None:
            raise DataIntegrityError("Paired host observations required")
        views.append(SiteView(lab, cue, site.hosts, fixed_point_moment(cue, site.hosts)))
    passed = frozenset(
        v.lab
        for v in views
        if screen_sender(v.cue, v.hosts, RotationLab(rotation=rotation, lab=v.lab)).status
        is PermutationStatus.PASSED
    )
    proxies = proxy_groups(
        DonorField(tuple(views), passed, rotation), donor_variant(), loso.train_panels
    )
    return _Transfer(
        [p.groups for p in proxies],
        ItemCount(sum(p.accepted for p in proxies)),
        ItemCount(sum(p.payload for p in proxies)),
    )


def _eval_site_data(
    loso: _LosoSiteData, store: dict[ExternalKey, list[FitMetrics]], recipient: ItemCount
) -> ExternalSplit:
    local: dict[ExternalKey, list[FitMetrics]] = {}
    accepted: list[ItemCount] = []
    payload: list[ItemCount] = []
    for mode in CueMode:
        cols = cue_columns(loso.cohort, mode)
        cues = [
            extract_cue_mode(program_means(panel), ref, mode, cols)
            for panel, ref in zip(loso.train_panels, loso.ben_refs, strict=True)
        ]
        paths = {Supervision.TRAFFIC: [traffic_groups(cue) for cue in cues]}
        if loso.cohort.dataset is ExternalDataset.TON_IOT:
            transfer = _host_groups(loso, cues)
            paths[Supervision.HOST] = transfer.groups
            accepted.append(transfer.accepted)
            payload.append(transfer.cost)
        for supervision, target in paths.items():
            for cfg in _cross_site_models():
                key = ExternalKey(supervision, mode, cfg.model)
                metrics = _score_loso_model(loso, target, cfg)
                store.setdefault(key, []).append(metrics)
                local[key] = [metrics]
    return ExternalSplit(
        recipient=recipient,
        calibration=ItemCount(len(loso.cal_panel.lengths)),
        test_benign=ItemCount(loso.test_ben.sum(dtype=np.int64).item()),
        test_positive=ItemCount((~loso.test_ben).sum(dtype=np.int64).item()),
        rows=aggregate_rows(loso.cohort.dataset, local),
        accepted=tuple(accepted),
        donor_bytes=tuple(payload),
    )


@step
def evaluate_external(dataset: ExternalDataset) -> ExternalReport:
    cohort = load_external_dataset(dataset)
    store: dict[ExternalKey, list[FitMetrics]] = {}
    if dataset is ExternalDataset.CICIOMT_2024:
        if cohort.calibration is None or len(cohort.sites) <= 1:
            raise DataIntegrityError("Missing native calibration or training sites")
        splits = (
            _eval_site_data(_build_ciciomt_site(cohort, cohort.calibration), store, ItemCount(0)),
        )
    else:
        splits = tuple(
            _eval_site_data(_build_loso_site(cohort, ItemCount(pos)), store, ItemCount(pos))
            for pos in range(len(cohort.sites))
        )
    return ExternalReport(
        dataset=dataset,
        site_count=ItemCount(len(cohort.sites)),
        splits=splits,
        rows=aggregate_rows(dataset, store),
    )
