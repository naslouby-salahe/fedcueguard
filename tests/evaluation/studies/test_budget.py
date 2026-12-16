from fedcueguard.evaluation.studies.budget import BudgetFit, RotationBudget, summarize_budget
from fedcueguard.types import (
    Architecture,
    BudgetVariant,
    ByteCount,
    FitMetrics,
    LeafCap,
    Metric,
    OperatingPoint,
    Rotation,
    Seed,
    Share,
    Switch,
    TeachingRule,
)

SMALL = BudgetVariant(rule=TeachingRule.PAIR, leaves=LeafCap(17))
FULL = BudgetVariant(rule=TeachingRule.DONOR, leaves=None)


def _metrics(coverage: float) -> FitMetrics:
    return {OperatingPoint.RANKING: {Metric.MATCHED_COVERAGE: Share(coverage)}}


def _rotation(
    recipient: Architecture, small: tuple[float, int], full: tuple[float, int], *, supported: bool
) -> RotationBudget:
    return RotationBudget(
        rotation=Rotation(seed=Seed(41), recipient=recipient),
        supported=Switch(supported),
        fits=(
            BudgetFit(variant=SMALL, metrics=_metrics(small[0]), size=ByteCount(small[1])),
            BudgetFit(variant=FULL, metrics=_metrics(full[0]), size=ByteCount(full[1])),
        ),
    )


def test_each_variant_is_averaged_and_sized_over_the_supported_rotations_only() -> None:
    report = summarize_budget(
        (
            _rotation(Architecture.ARM, (0.1, 9), (0.2, 99), supported=False),
            _rotation(Architecture.MIPS, (0.6, 2600), (0.8, 100000), supported=True),
            _rotation(Architecture.MIPSEL, (0.8, 2700), (1.0, 108000), supported=True),
            _rotation(Architecture.X86, (0.7, 2650), (0.9, 104000), supported=True),
        )
    )
    assert report.supported_fits == 3
    small, full = report.variants
    assert (small.variant, full.variant) == (SMALL, FULL)
    assert abs(small.means[OperatingPoint.RANKING][Metric.MATCHED_COVERAGE] - 0.7) < 1e-12
    assert abs(full.means[OperatingPoint.RANKING][Metric.MATCHED_COVERAGE] - 0.9) < 1e-12
    assert (small.size.smallest, small.size.median, small.size.largest) == (2600, 2650, 2700)
    assert (full.size.smallest, full.size.median, full.size.largest) == (100000, 104000, 108000)
    assert len(report.results) == 4
