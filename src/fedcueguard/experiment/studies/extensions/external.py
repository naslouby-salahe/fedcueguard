from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.core.cue import extract_cue_mode
from fedcueguard.core.partition import program_means, traffic_groups
from fedcueguard.datasets.external.loader import load_external_dataset
from fedcueguard.datasets.external.parsing import slice_site_panels
from fedcueguard.evaluation.studies.extensions.external import (
    ExternalKey,
    ExternalReport,
    ExternalSplit,
    ModelOutcome,
    aggregate_rows,
)
from fedcueguard.experiment.adaptive.transfer import (
    LosoSite,
    Scored,
    Transfer,
    adaptive_scores,
    gated_groups,
    host_groups,
    novel_episodes,
    novel_metrics,
    reference_subset,
    stream_outcome,
)
from fedcueguard.experiment.compact import CrossSiteCompactSpec, cross_site_compact_scores
from fedcueguard.experiment.studies.forests import (
    CrossSiteForestSpec,
    cross_site_forest_scores,
)
from fedcueguard.experiment.support import measure_panels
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
    FloatVector,
    ItemCount,
    Panels,
    Rotation,
    Seed,
    Supervision,
    Switch,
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
    boosted: Switch | None


def _ton_columns(cohort: ExternalCohort) -> tuple[ColumnIndex, ...]:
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


def _native_columns(cohort: ExternalCohort, mode: CueMode) -> tuple[ColumnIndex, ...]:
    rules = study_config()
    indices = (rules.cue.column,) if mode is CueMode.SINGLE_COLUMN else rules.cue.columns
    names = [rules.contract.network_columns[i] for i in indices]
    if all(name in cohort.columns for name in names):
        return tuple(ColumnIndex(cohort.columns.index(name)) for name in names)
    every = tuple(ColumnIndex(i) for i in range(len(cohort.columns)))
    return every[:1] if mode is CueMode.SINGLE_COLUMN else every


def cue_columns(cohort: ExternalCohort, mode: CueMode) -> tuple[ColumnIndex, ...]:
    if cohort.dataset is ExternalDataset.TON_IOT and TonColumn.CONN_UNESTABLISHED in cohort.columns:
        return _ton_columns(cohort)
    return _native_columns(cohort, mode)


def _cross_site_models() -> tuple[_ModelConfig, ...]:
    rules = study_config()
    return (
        _ModelConfig(
            ExternalModelName.COMPACT_THREE_CYCLE_FLOAT32,
            rules.compact.cycles,
            UploadPrecision.FLOAT32,
            Accounting.EXPOSURE,
            None,
        ),
        _ModelConfig(
            ExternalModelName.COMPACT_TWO_CYCLE_UINT8,
            rules.edge.secondary_cycles,
            UploadPrecision.UINT8,
            Accounting.EXPOSURE,
            None,
        ),
        _ModelConfig(
            ExternalModelName.COMPACT_THREE_CYCLE_WINDOW,
            rules.compact.cycles,
            UploadPrecision.FLOAT32,
            Accounting.WINDOW,
            None,
        ),
        _ModelConfig(
            ExternalModelName.FOREST_SMALL_PAIR,
            rules.compact.cycles,
            UploadPrecision.FLOAT32,
            None,
            None,
        ),
        _ModelConfig(
            ExternalModelName.FOREST_FULL_DONOR,
            rules.compact.cycles,
            UploadPrecision.FLOAT32,
            None,
            None,
        ),
        _ModelConfig(
            ExternalModelName.COMPACT_ADAPTIVE,
            rules.compact.cycles,
            rules.adaptive.upload_precision,
            None,
            Switch(0),
        ),
        _ModelConfig(
            ExternalModelName.COMPACT_ADAPTIVE_BOOSTED,
            rules.compact.cycles,
            rules.adaptive.upload_precision,
            None,
            Switch(1),
        ),
    )


def _baseline_scores(loso: LosoSite, groups: list[FloatVector], cfg: _ModelConfig) -> Scored:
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
    return Scored(scores, loso.cal_panel)


def _outcome(loso: LosoSite, scored: Scored, novel: BoolVector) -> ModelOutcome:
    metrics = measure_panels(loso.test_panel, scored.calibration, scored.scores, loso.test_ben)
    false_alerts, coverage = stream_outcome(loso, scored)
    filtered = novel_metrics(loso, scored, novel) if not novel.all() else metrics
    return ModelOutcome(
        metrics, filtered, ItemCount(len(scored.calibration.lengths)), false_alerts, coverage
    )


def _controls(
    loso: LosoSite, groups: list[FloatVector], supervision: Supervision
) -> dict[ExternalModelName, Scored]:
    subset, target = reference_subset(loso, groups)
    models = {cfg.model: cfg for cfg in _cross_site_models()}
    result = {
        ExternalModelName.REFERENCE_COMPACT: _baseline_scores(
            subset, target, models[ExternalModelName.COMPACT_THREE_CYCLE_FLOAT32]
        ),
        ExternalModelName.REFERENCE_FOREST: _baseline_scores(
            subset, target, models[ExternalModelName.FOREST_FULL_DONOR]
        ),
    }
    if supervision is Supervision.HOST:
        result[ExternalModelName.REFERENCE_ADAPTIVE] = adaptive_scores(
            loso, groups, Switch(1), Supervision.TRAFFIC
        )
    else:
        result[ExternalModelName.REFERENCE_UNLABELED] = adaptive_scores(
            loso, [np.ones_like(g) for g in groups], Switch(1), supervision
        )
    return result


@dataclass(frozen=True, slots=True)
class _TrainSide:
    panels: list[Panels]
    ben_refs: list[np.ndarray]
    references: list[BoolVector]


def _reference_flags(site: ExternalSite) -> BoolVector:
    benign = [i for i, bucket in enumerate(site.buckets) if bucket is TrafficBucket.BENIGN]
    flags = np.zeros(len(site.buckets), dtype=np.bool_)
    flags[benign[: study_config().external.reference_cap]] = True
    return flags


def _train_panel_refs(train_sites: Sequence[ExternalSite]) -> _TrainSide:
    flags = [_reference_flags(site) for site in train_sites]
    return _TrainSide(
        [site.panels for site in train_sites],
        [program_means(site.panels)[flag] for site, flag in zip(train_sites, flags, strict=True)],
        flags,
    )


def build_loso_site(cohort: ExternalCohort, rec_pos: ItemCount) -> LosoSite:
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
    side = _train_panel_refs(train_sites)
    return LosoSite(
        cohort=cohort,
        train_sites=train_sites,
        train_panels=side.panels,
        ben_refs=side.ben_refs,
        references=side.references,
        test_panel=test_panel,
        cal_panel=cal_panel,
        all_windows=np.vstack([test_panel.windows, cal_panel.windows]),
        test_ben=test_ben,
        seed=Seed(study_config().edge.rotations[0].seed + rec_pos),
        rec_arch=list(Architecture)[rec_pos % len(Architecture)],
    )


def _build_ciciomt_site(cohort: ExternalCohort, cal_panel: Panels) -> LosoSite:
    test_site = cohort.sites[0]
    side = _train_panel_refs(cohort.sites[1:])
    test_ben: BoolVector = np.array(
        [bucket is TrafficBucket.BENIGN for bucket in test_site.buckets], dtype=np.bool_
    )
    return LosoSite(
        cohort=cohort,
        train_sites=cohort.sites[1:],
        train_panels=side.panels,
        ben_refs=side.ben_refs,
        references=side.references,
        test_panel=test_site.panels,
        cal_panel=cal_panel,
        all_windows=np.vstack([test_site.panels.windows, cal_panel.windows]),
        test_ben=test_ben,
        seed=Seed(study_config().edge.rotations[0].seed),
        rec_arch=Architecture.X86,
    )


@dataclass(frozen=True, slots=True)
class _Paths:
    baseline: dict[Supervision, list[FloatVector]]
    adaptive: dict[Supervision, list[FloatVector]]
    transfer: Transfer | None


def _supervision_paths(loso: LosoSite, cues: Sequence[FloatVector]) -> _Paths:
    traffic = [traffic_groups(cue) for cue in cues]
    if loso.cohort.dataset is not ExternalDataset.TON_IOT:
        return _Paths({Supervision.TRAFFIC: traffic}, {Supervision.TRAFFIC: traffic}, None)
    transfer = host_groups(loso, cues)
    gated = gated_groups(loso, transfer.groups, traffic)
    return _Paths(
        {Supervision.TRAFFIC: traffic, Supervision.HOST: transfer.groups},
        {Supervision.TRAFFIC: traffic, Supervision.HOST: gated},
        transfer,
    )


def _mode_paths(loso: LosoSite, mode: CueMode) -> _Paths:
    cols = cue_columns(loso.cohort, mode)
    cues = [
        extract_cue_mode(program_means(panel), ref, mode, cols)
        for panel, ref in zip(loso.train_panels, loso.ben_refs, strict=True)
    ]
    return _supervision_paths(loso, cues)


@step
def fixed_scores(loso: LosoSite) -> FloatVector:
    paths = _mode_paths(loso, CueMode.MULTICUE_MAXZ)
    cfg = next(
        c for c in _cross_site_models() if c.model is ExternalModelName.COMPACT_THREE_CYCLE_FLOAT32
    )
    return _baseline_scores(loso, paths.baseline[Supervision.TRAFFIC], cfg).scores


def _eval_mode(
    loso: LosoSite, mode: CueMode, novel: BoolVector, sink: dict[ExternalKey, list[ModelOutcome]]
) -> Transfer | None:
    paths = _mode_paths(loso, mode)
    for supervision, target in paths.baseline.items():
        for cfg in _cross_site_models():
            chosen = target if cfg.boosted is None else paths.adaptive[supervision]
            scored = (
                _baseline_scores(loso, chosen, cfg)
                if cfg.boosted is None
                else adaptive_scores(loso, chosen, cfg.boosted, supervision)
            )
            sink[ExternalKey(supervision, mode, cfg.model)] = [_outcome(loso, scored, novel)]
        if mode is CueMode.MULTICUE_MAXZ:
            for name, scored in _controls(loso, target, supervision).items():
                sink[ExternalKey(supervision, mode, name)] = [_outcome(loso, scored, novel)]
    return paths.transfer


def _eval_site_data(
    loso: LosoSite, store: dict[ExternalKey, list[ModelOutcome]], recipient: ItemCount
) -> ExternalSplit:
    local: dict[ExternalKey, list[ModelOutcome]] = {}
    accepted: list[ItemCount] = []
    payload: list[ItemCount] = []
    novel = novel_episodes(loso)
    for mode in CueMode:
        transfer = _eval_mode(loso, mode, novel, local)
        if transfer is not None:
            accepted.append(transfer.accepted)
            payload.append(transfer.cost)
    for key, outcomes in local.items():
        store.setdefault(key, []).extend(outcomes)
    return ExternalSplit(
        recipient=recipient,
        calibration=ItemCount(len(loso.cal_panel.lengths)),
        test_benign=ItemCount(loso.test_ben.sum(dtype=np.int64).item()),
        repeated_positive=ItemCount((~novel & ~loso.test_ben).sum(dtype=np.int64).item()),
        test_positive=ItemCount((~loso.test_ben).sum(dtype=np.int64).item()),
        rows=aggregate_rows(loso.cohort.dataset, local),
        accepted=tuple(accepted),
        donor_bytes=tuple(payload),
    )


@step
def evaluate_external(dataset: ExternalDataset) -> ExternalReport:
    cohort = load_external_dataset(dataset)
    store: dict[ExternalKey, list[ModelOutcome]] = {}
    if dataset is ExternalDataset.CICIOMT_2024:
        if cohort.calibration is None or len(cohort.sites) <= 1:
            raise DataIntegrityError("Missing native calibration or training sites")
        splits = (
            _eval_site_data(_build_ciciomt_site(cohort, cohort.calibration), store, ItemCount(0)),
        )
    else:
        splits = tuple(
            _eval_site_data(build_loso_site(cohort, ItemCount(pos)), store, ItemCount(pos))
            for pos in range(len(cohort.sites))
        )
    return ExternalReport(
        dataset=dataset,
        site_count=ItemCount(len(cohort.sites)),
        splits=splits,
        rows=aggregate_rows(dataset, store),
    )
