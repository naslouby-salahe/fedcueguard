from fedcueguard.config import study_config
from fedcueguard.evaluation.compact import (
    CompactReport,
    LayoutFit,
    RotationCompact,
    VariantFit,
    summarize_compact,
)
from fedcueguard.evaluation.studies.attribution import attribute
from fedcueguard.evaluation.studies.budget import (
    BudgetFit,
    BudgetReport,
    RotationBudget,
    summarize_budget,
)
from fedcueguard.types import (
    Accounting,
    Architecture,
    BudgetVariant,
    ByteCount,
    CompactVariant,
    Contender,
    Contrast,
    FitMetrics,
    GroupRule,
    ItemCount,
    Metric,
    OperatingPoint,
    Rotation,
    Seed,
    Share,
    Switch,
    TeachingRule,
)

RECIPIENTS = (Architecture.ARM, Architecture.MIPS, Architecture.MIPSEL, Architecture.X86)


def _metrics(coverage: float) -> FitMetrics:
    return {OperatingPoint.RANKING: {Metric.MATCHED_COVERAGE: Share(coverage)}}


def _variants() -> dict[Contender, CompactVariant]:
    return {
        Contender.COMPACT: study_config().compact.released,
        Contender.TWO_PEERS: CompactVariant(
            rule=GroupRule.DONOR, accounting=Accounting.EXPOSURE, donors=ItemCount(2)
        ),
        Contender.LOCAL_HOST: CompactVariant(
            rule=GroupRule.LOCAL_HOST, accounting=Accounting.EXPOSURE, donors=ItemCount(0)
        ),
        Contender.WINDOW: CompactVariant(
            rule=GroupRule.DONOR, accounting=Accounting.WINDOW, donors=ItemCount(1)
        ),
        Contender.VOTE: CompactVariant(
            rule=GroupRule.DONOR, accounting=Accounting.VOTE, donors=ItemCount(1)
        ),
        Contender.ABOVE_MEAN: CompactVariant(
            rule=GroupRule.ABOVE_MEAN, accounting=Accounting.EXPOSURE, donors=ItemCount(0)
        ),
    }


def _arms(index: int) -> dict[Contender, float]:
    base = 0.6 + 0.1 * index
    return {
        Contender.COMPACT: base,
        Contender.TWO_PEERS: base + {0: 0.0, 1: -0.01, 2: 0.01, 3: 1e-12}[index],
        Contender.LOCAL_HOST: base - 0.02,
        Contender.WINDOW: base - 0.03,
        Contender.VOTE: base + {0: 0.0, 1: -0.01, 2: 0.0, 3: 0.01}[index],
        Contender.ABOVE_MEAN: base - 0.05,
        Contender.SMALL_FOREST: base - 0.04,
        Contender.FULL_FOREST: base + 0.01,
    }


def _reports() -> tuple[CompactReport, BudgetReport]:
    small = BudgetVariant(rule=TeachingRule.PAIR, leaves=study_config().budget.leaves)
    full = BudgetVariant(rule=TeachingRule.DONOR, leaves=None)
    compact: list[RotationCompact] = []
    budget: list[RotationBudget] = []
    for index, recipient in enumerate(RECIPIENTS):
        rotation = Rotation(seed=Seed(41), recipient=recipient)
        arms = _arms(index)
        supported = Switch(recipient is not Architecture.ARM)
        compact.append(
            RotationCompact(
                rotation=rotation,
                supported=supported,
                donors_used=ItemCount(1),
                fits=tuple(
                    VariantFit(
                        variant=variant,
                        layouts=(
                            LayoutFit(
                                metrics=_metrics(arms[contender]),
                                detector_bytes=ByteCount(9),
                                upload_bytes=ByteCount(9),
                                donor_bytes=ByteCount(0),
                                mask_bytes=ByteCount(0),
                            ),
                        ),
                    )
                    for contender, variant in _variants().items()
                ),
            )
        )
        budget.append(
            RotationBudget(
                rotation=rotation,
                supported=supported,
                fits=(
                    BudgetFit(
                        variant=small,
                        metrics=_metrics(arms[Contender.SMALL_FOREST]),
                        size=ByteCount(9),
                    ),
                    BudgetFit(
                        variant=full,
                        metrics=_metrics(arms[Contender.FULL_FOREST]),
                        size=ByteCount(9),
                    ),
                ),
            )
        )
    return summarize_compact(tuple(compact)), summarize_budget(tuple(budget))


def test_each_contrast_pairs_the_supported_rotations_and_counts_ties_within_the_tolerance() -> None:
    gains = attribute(*_reports()).contrasts
    assert set(gains) == set(Contrast)
    window = gains[Contrast.EXPOSURE_VERSUS_WINDOW]
    assert (window.wins, window.losses, window.ties) == (3, 0, 0)
    assert abs(window.mean_difference - 0.03) < 1e-12
    two = gains[Contrast.ONE_VERSUS_TWO]
    assert (two.wins, two.losses, two.ties) == (1, 1, 1)
    vote = gains[Contrast.COUNTS_VERSUS_SCORES]
    assert (vote.wins, vote.losses, vote.ties) == (1, 1, 1)
    small = gains[Contrast.COMPACT_VERSUS_SMALL_FOREST]
    assert abs(small.median_difference - 0.04) < 1e-12


def test_the_recipient_table_averages_only_supported_rotations_for_every_contender() -> None:
    table = attribute(*_reports()).recipients
    assert set(table) == {Architecture.MIPS, Architecture.MIPSEL, Architecture.X86}
    assert set(table[Architecture.MIPS]) == set(Contender)
    assert abs(table[Architecture.MIPSEL][Contender.COMPACT] - 0.8) < 1e-12
    assert abs(table[Architecture.X86][Contender.FULL_FOREST] - 0.91) < 1e-12
