from dataclasses import dataclass

from fedcueguard.evaluation.compact import CompactReport
from fedcueguard.evaluation.studies.attribution import AttributionReport
from fedcueguard.evaluation.studies.budget import BudgetReport
from fedcueguard.evaluation.studies.costs import CostReport
from fedcueguard.evaluation.studies.federated import FederatedReport
from fedcueguard.evaluation.studies.forests import ForestReport
from fedcueguard.evaluation.studies.sources.enrichment import EnrichmentReport
from fedcueguard.evaluation.studies.sources.subsets import SubsetReport
from fedcueguard.evaluation.studies.uncertainty import UncertaintyReport
from fedcueguard.paths import (
    attribution_report_path,
    budget_report_path,
    compact_report_path,
    cost_report_path,
    enrichment_report_path,
    federated_report_path,
    forest_report_path,
    subset_report_path,
    uncertainty_report_path,
)
from fedcueguard.runtime.logs import step
from fedcueguard.runtime.storage import read_record


@dataclass(frozen=True, slots=True)
class Reports:
    compact: CompactReport
    forests: ForestReport
    budget: BudgetReport
    federated: FederatedReport
    subsets: SubsetReport
    enrichment: EnrichmentReport
    attribution: AttributionReport
    uncertainty: UncertaintyReport
    costs: CostReport


@step
def load_reports() -> Reports:
    return Reports(
        compact=read_record(compact_report_path(), CompactReport),
        forests=read_record(forest_report_path(), ForestReport),
        budget=read_record(budget_report_path(), BudgetReport),
        federated=read_record(federated_report_path(), FederatedReport),
        subsets=read_record(subset_report_path(), SubsetReport),
        enrichment=read_record(enrichment_report_path(), EnrichmentReport),
        attribution=read_record(attribution_report_path(), AttributionReport),
        uncertainty=read_record(uncertainty_report_path(), UncertaintyReport),
        costs=read_record(cost_report_path(), CostReport),
    )
