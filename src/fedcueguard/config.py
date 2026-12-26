from collections.abc import Mapping
from functools import cache
from pathlib import Path
from typing import Annotated, Self

import yaml
from annotated_types import Ge, Gt, Le, Lt, MinLen
from pydantic import ValidationError, model_validator

from fedcueguard.types import (
    Architecture,
    ArtifactName,
    BlockRows,
    ByteCount,
    CallCount,
    CellBits,
    ClipLimit,
    ClusterFolds,
    ColumnIndex,
    ColumnName,
    CommandVocab,
    CompactVariant,
    ComparisonRule,
    ConfigurationError,
    CosineCount,
    CueMode,
    CycleCount,
    DatasetName,
    DecayFactor,
    DirectoryName,
    DropoutRate,
    EpisodeSeconds,
    EvidenceHorizon,
    FamilyLabel,
    FeatureCut,
    FeatureSampling,
    FileDigest,
    FileName,
    FoldCount,
    ForestSize,
    FractionBits,
    FrozenRecord,
    HorizonLimit,
    IntervalSeconds,
    ItemCount,
    LayoutCount,
    LeafCap,
    LeafWindows,
    LevelBits,
    LogRetention,
    ManifestDigests,
    MinTopk,
    MixtureShare,
    NormFloor,
    PairLimit,
    PassingRows,
    Penalty,
    PermutationCount,
    PlaneCount,
    Pooling,
    PreparedTable,
    PrivacyDelta,
    PrivacyEpsilon,
    QuantileCount,
    RegularizationScale,
    RepeatCount,
    Repetition,
    RestartCount,
    Rotation,
    RoundCount,
    SampleCap,
    ScaleFactor,
    ScaleFloor,
    ScoreValue,
    Seed,
    SeedStride,
    Share,
    SiteCount,
    Smoothing,
    SpreadFloor,
    StabilityPenalty,
    StepCount,
    SubsetVariant,
    SupportMinimum,
    Switch,
    TeachingRule,
    TextEncoding,
    TieTolerance,
    TopkDivisor,
    TreeCount,
    TrimDivisor,
    Unit,
    UploadPrecision,
    UtilityMargin,
    WindowCount,
    WorkerCount,
)


class RuntimeSettings(FrozenRecord):
    workers: WorkerCount
    report_every_seconds: IntervalSeconds
    calls_logged_in_full: CallCount
    hash_code: Switch
    kept_run_logs: LogRetention


class DevelopmentFile(FrozenRecord):
    name: FileName
    sha256: FileDigest


class SourceTables(FrozenRecord):
    programs: DevelopmentFile
    windows: DevelopmentFile


class DevelopmentTables(FrozenRecord):
    source: SourceTables
    prepared: Annotated[Mapping[PreparedTable, FileDigest], MinLen(len(PreparedTable))]


class DataContract(FrozenRecord):
    traffic_batch: BlockRows
    host_batch: BlockRows
    sampling_seed: Seed
    programs: ItemCount
    benign_programs: ItemCount
    windows_per_program: WindowCount
    panel_lengths_sha256: FileDigest
    windows_sha256: FileDigest
    syscall_totals_sha256: FileDigest
    network_columns: Annotated[tuple[ColumnName, ...], MinLen(1)]


class SplitRules(FrozenRecord):
    similarity: Share
    norm_floor: NormFloor
    block_rows: BlockRows
    training_below: Share
    adaptation_below: Share
    calibration_below: Share

    @model_validator(mode="after")
    def ordered_roles(self) -> Self:
        if not 0 < self.training_below < self.adaptation_below < self.calibration_below < 1:
            raise ValueError("Split boundaries must give each role a positive probability")
        return self


class CueRules(FrozenRecord):
    mode: CueMode
    column: ColumnIndex
    columns: Annotated[tuple[ColumnIndex, ...], MinLen(1)]
    spread_floor: SpreadFloor
    deviation_floor: ScaleFloor
    z_clip: ClipLimit
    robust_floor: ScaleFloor
    mad_scale: ScaleFactor
    lower_quartile: Share
    upper_quartile: Share
    topk_divisor: TopkDivisor
    min_topk: MinTopk


class PrivacyRules(FrozenRecord):
    moment_epsilon: PrivacyEpsilon
    upload_epsilon: PrivacyEpsilon
    delta: PrivacyDelta
    cue_clip: ClipLimit
    host_l2_clip: ClipLimit
    denoise_uploads: Switch
    stream: Seed


class PermutationRules(FrozenRecord):
    permutations: PermutationCount
    passing_rows: PassingRows
    stream: Seed
    tie_tolerance: TieTolerance

    @model_validator(mode="after")
    def refuse_a_limit_that_always_passes(self) -> Self:
        if self.passing_rows >= self.permutations:
            raise ValueError("passing_rows must be below permutations")
        return self


class TeacherRules(FrozenRecord):
    fraction_bits: FractionBits
    trim_divisor: TrimDivisor


class ForestRules(FrozenRecord):
    trees: TreeCount
    leaf_windows: LeafWindows
    features_per_split: FeatureSampling
    seed_per_rotation: Seed
    seed_per_recipient: Seed


class UncertaintyRules(FrozenRecord):
    seed: Seed
    comparators: Annotated[tuple[ComparisonRule, ...], MinLen(1)]
    draws: Annotated[ItemCount, Gt(0)]
    lower: Share
    upper: Share

    @model_validator(mode="after")
    def ordered_interval(self) -> Self:
        if self.lower >= self.upper:
            raise ValueError("The lower quantile must be below the upper quantile")
        return self


class FaultRules(FrozenRecord):
    stream: Seed
    repetitions: Annotated[ItemCount, Gt(0)]
    corrupted: Annotated[tuple[Annotated[ItemCount, Gt(0), Lt(len(Architecture))], ...], MinLen(1)]


class EnrichmentRules(FrozenRecord):
    programs: ItemCount
    stream: Seed
    repetitions: Annotated[ItemCount, Gt(0)]
    positives: Annotated[tuple[ItemCount, ...], MinLen(1)]

    @model_validator(mode="after")
    def require_both_classes(self) -> Self:
        if not all(0 < count < self.programs for count in self.positives):
            raise ValueError("Every training mix needs both positive and benign programs")
        return self


class ScaleBlock(FrozenRecord):
    scale: ScaleFactor
    count: CosineCount


class BaselineRules(FrozenRecord):
    trees: TreeCount
    depth: BlockRows
    workers: WorkerCount
    seed: Seed
    alignment_seed: Seed
    alignment_programs: SampleCap
    width: BlockRows
    batch: BlockRows
    rounds: RoundCount
    rate: Penalty
    decay: Penalty
    proximal: Penalty
    temperature: ScaleFactor
    cooling: DecayFactor
    cooling_rounds: RoundCount
    cosine: Share
    distill: Share
    match: Share
    norm_floor: NormFloor
    corruption: Share


class MatchedRules(FrozenRecord):
    rules: Annotated[tuple[TeachingRule, ...], MinLen(1)]
    adapted: Annotated[tuple[TeachingRule, ...], MinLen(1)]
    map_seed: Seed
    cosines: CosineCount
    blocks: Annotated[tuple[ScaleBlock, ...], MinLen(1)]
    deviation_floor: ScaleFloor
    clip: ClipLimit
    ridge: Penalty
    personal: Penalty
    rounds: RoundCount
    local_steps: StepCount

    @model_validator(mode="after")
    def blocks_cover_every_cosine(self) -> Self:
        allowed = {TeachingRule.RANKS, TeachingRule.CUE, TeachingRule.HYBRID}
        if not set(self.adapted) <= allowed.intersection(self.rules):
            raise ValueError("Adaptation requires network-only targets fitted by the shared model")
        if sum(block.count for block in self.blocks) != self.cosines:
            raise ValueError("The cosine blocks must add up to the cosine count")
        return self


class BudgetRules(FrozenRecord):
    leaves: LeafCap
    header: ByteCount
    donors: ItemCount
    capped: Annotated[tuple[TeachingRule, ...], MinLen(1)]
    uncapped: Annotated[tuple[TeachingRule, ...], MinLen(1)]


class ForestStudyRules(FrozenRecord):
    rules: Annotated[tuple[TeachingRule, ...], MinLen(1)]
    poolings: Annotated[tuple[Pooling, ...], MinLen(1)]
    own_trees: TreeCount
    other_trees: TreeCount


class EvaluationRules(FrozenRecord):
    false_alert_rate: Annotated[Share, Gt(0), Lt(1)]
    support_minimum: SupportMinimum
    indicator_quantiles: Annotated[tuple[Share, ...], MinLen(1)]
    paired_tolerance: TieTolerance


class CalibrationRules(FrozenRecord):
    alert_rate: Annotated[Share, Gt(0), Lt(1)]
    excess_probability: Annotated[Share, Gt(0), Lt(1)]
    deduplicate_components: Switch
    pool_peer_maxima: Switch
    aci_step: Share
    aci_window: Annotated[ItemCount, Gt(0)]
    aci_min_rate: Annotated[Share, Gt(0), Lt(1)]
    aci_max_rate: Annotated[Share, Gt(0), Lt(1)]

    @model_validator(mode="after")
    def ordered_adaptive_rates(self) -> Self:
        if self.aci_min_rate >= self.aci_max_rate:
            raise ValueError("aci_min_rate must be below aci_max_rate")
        return self


class ProtocolRules(FrozenRecord):
    initial_planes: PlaneCount
    short_planes: PlaneCount
    refinement_limit: PairLimit


class CompactRules(FrozenRecord):
    cell_bits: CellBits
    teacher_folds: Annotated[FoldCount, Ge(2)]
    cycles: CycleCount
    first_layout: Repetition
    layouts: LayoutCount
    seed_offset: Seed
    layout_stride: SeedStride
    cycle_stride: SeedStride
    smoothing: Smoothing
    scale_floor: ScaleFloor
    kmeans_restarts: RestartCount
    level_bits: Annotated[LevelBits, Ge(2), Le(Unit.BITS_PER_BYTE)]
    upload_precision: UploadPrecision
    local_benign_weight: Share
    released: CompactVariant
    variants: Annotated[tuple[CompactVariant, ...], MinLen(1)]


class EdgeRules(FrozenRecord):
    rotations: Annotated[tuple[Rotation, ...], MinLen(1)]
    secondary_cycles: CycleCount


class ProfileStudyRules(FrozenRecord):
    cycles: Annotated[tuple[CycleCount, ...], MinLen(1)]
    precisions: Annotated[tuple[UploadPrecision, ...], MinLen(1)]
    mixtures: Annotated[tuple[MixtureShare, ...], MinLen(1)]
    cuts: Annotated[tuple[FeatureCut, ...], MinLen(1)]
    median_quantiles: Annotated[tuple[Share, ...], MinLen(1)]
    quartile_quantiles: Annotated[tuple[Share, ...], MinLen(1)]
    small_leaves: LeafCap


class GeneralizationRules(FrozenRecord):
    calibration_size: Annotated[ItemCount, Gt(0)]
    arm_calibration: Annotated[ItemCount, Gt(0)]
    benign_stream: Seed
    attack_stream: Seed
    support_stream: Seed
    corruption_stream: Seed
    flip_rates: Annotated[tuple[Share, ...], MinLen(1)]
    cluster_folds: ClusterFolds
    partial_rates: Annotated[tuple[DropoutRate, ...], MinLen(1)]
    dropout_rates: Annotated[tuple[DropoutRate, ...], MinLen(1)]
    source_family: FamilyLabel


class PerturbationStudyRules(FrozenRecord):
    epsilons: Annotated[tuple[PrivacyEpsilon, ...], MinLen(1)]
    delta: PrivacyDelta
    denoise: Annotated[tuple[Switch, ...], MinLen(1)]


class DriftStudyRules(FrozenRecord):
    sliding_windows: Annotated[tuple[ItemCount, ...], MinLen(1)]
    decay_factors: Annotated[tuple[DecayFactor, ...], MinLen(1)]
    aci_steps: Annotated[tuple[Share, ...], MinLen(1)]
    decay_buffer: ItemCount


class CalibrationCurveRules(FrozenRecord):
    sample_counts: Annotated[tuple[ItemCount, ...], MinLen(1)]
    draws: RepeatCount
    seed: Seed


class ExternalRules(FrozenRecord):
    episode_seconds: EpisodeSeconds
    command_vocab: CommandVocab
    windows_per_episode: WindowCount
    site_count: SiteCount
    block_episodes: SampleCap
    guard_episodes: ItemCount
    benign_cap: SampleCap
    attack_cap: SampleCap
    max_window_value: ClipLimit
    reference_cap: SampleCap
    stream_window: ItemCount


class AdaptiveRules(FrozenRecord):
    max_tests: ItemCount
    external_max_tests: ItemCount
    max_per_column: ItemCount
    stability_penalty: StabilityPenalty
    dev_stability_penalty: StabilityPenalty
    base_cycles: CycleCount
    boost_cycles: CycleCount
    boost_eta: Share
    dev_worst_mix: Share
    external_worst_mix: Share
    external_smoothing: Smoothing
    local_adapt_fraction: Share
    local_adapt_weight: Share
    oof_margin: UtilityMargin
    quantile_low: Share
    quantile_high: Share
    upload_precision: UploadPrecision
    logit_clip: ClipLimit
    boost_floor: Share
    rate_floor: NormFloor
    var_floor: NormFloor
    tie_tolerance: TieTolerance
    oof_low_quantile: Share
    oof_high_quantile: Share
    min_positive_samples: ItemCount
    quantile_points: QuantileCount
    min_base_columns: ItemCount
    min_adapt_runs: ItemCount
    min_strict_runs: ItemCount
    oof_cycles: CycleCount


class ResidualRules(FrozenRecord):
    floor: Share
    logistic_c: RegularizationScale
    logistic_iterations: ItemCount
    reset_k_slow: EvidenceHorizon
    reset_alpha_fast: Annotated[Share, Gt(0)]
    reset_up: ScoreValue
    reset_down: ScoreValue
    reset_floor: ScoreValue
    reset_horizon_cap: HorizonLimit
    reset_seed_steps: HorizonLimit
    reset_fast_penalty: EvidenceHorizon


class StudyConfig(FrozenRecord):
    dataset: DatasetName
    tables: DevelopmentTables
    contract: DataContract
    split: SplitRules
    cue: CueRules
    privacy: PrivacyRules
    sender: PermutationRules
    receiver: PermutationRules
    teacher: TeacherRules
    forest: ForestRules
    forest_study: ForestStudyRules
    budget: BudgetRules
    baselines: BaselineRules
    matched: MatchedRules
    faults: FaultRules
    uncertainty: UncertaintyRules
    subsets: Annotated[tuple[SubsetVariant, ...], MinLen(1)]
    enrichment: EnrichmentRules
    cost_repeats: RepeatCount
    evaluation: EvaluationRules
    calibration: CalibrationRules
    protocol: ProtocolRules
    compact: CompactRules
    edge: EdgeRules
    profiles: ProfileStudyRules
    generalization: GeneralizationRules
    perturbations: PerturbationStudyRules
    drift: DriftStudyRules
    calibration_curve: CalibrationCurveRules
    external: ExternalRules
    adaptive: AdaptiveRules
    residual: ResidualRules
    expected_manifests: Annotated[ManifestDigests, MinLen(1)]

    @model_validator(mode="after")
    def refuse_more_planes_than_a_coefficient_has(self) -> Self:
        planes = (self.protocol.initial_planes, self.protocol.short_planes)
        if max(planes) > self.teacher.fraction_bits:
            raise ValueError("planes cannot exceed fraction_bits")
        return self


def load_config[Record: FrozenRecord](path: Path, model: type[Record]) -> Record:
    try:
        text = path.read_text(encoding=TextEncoding.UTF8)
        return model.model_validate(yaml.safe_load(text))
    except (OSError, yaml.YAMLError, ValidationError) as error:
        raise ConfigurationError(f"Invalid configuration {path}: {error}") from error


def study_config_path() -> Path:
    return Path(DirectoryName.CONFIGS) / ArtifactName.STUDY_CONFIG


def runtime_config_path() -> Path:
    return Path(DirectoryName.CONFIGS) / ArtifactName.RUNTIME_CONFIG


@cache
def runtime_settings() -> RuntimeSettings:
    return load_config(runtime_config_path(), RuntimeSettings)


@cache
def study_config() -> StudyConfig:
    return load_config(study_config_path(), StudyConfig)


class ReplayConfig(FrozenRecord):
    flip_rates: Annotated[tuple[Share, ...], MinLen(1)]
    complementary_size: Annotated[ItemCount, Gt(0)]
    batches: BlockRows
    tolerance: TieTolerance
    fixed_tolerance: TieTolerance
    forest_sizes: Annotated[tuple[ForestSize, ...], MinLen(1)]


def replay_config_path() -> Path:
    return Path(DirectoryName.CONFIGS) / ArtifactName.REPLAY_CONFIG


@cache
def replay_config() -> ReplayConfig:
    return load_config(replay_config_path(), ReplayConfig)
