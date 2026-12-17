from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel

from fedcueguard.datasets.programs import Programs
from fedcueguard.datasets.splits import SplitReport
from fedcueguard.experiment.screen import screen_senders
from fedcueguard.experiment.studies.extensions.calibration import evaluate_calibration_curve
from fedcueguard.experiment.studies.extensions.drift import evaluate_drift
from fedcueguard.experiment.studies.extensions.external import evaluate_external
from fedcueguard.experiment.studies.extensions.generalization import evaluate_generalization
from fedcueguard.experiment.studies.extensions.perturbations import evaluate_perturbations
from fedcueguard.experiment.studies.extensions.profiles import evaluate_profiles
from fedcueguard.experiment.studies.extensions.replicate import evaluate_replication
from fedcueguard.paths import (
    calibration_curve_report_path,
    drift_report_path,
    external_report_path,
    generalization_report_path,
    perturbation_report_path,
    profiles_report_path,
    replicate_report_path,
)
from fedcueguard.runtime.logs import step
from fedcueguard.types import ExtensionStudy, ExtensionTarget, ExternalDataset, ItemCount, LogEvent


@dataclass(frozen=True, slots=True)
class ExtensionOutput:
    path: Path
    record: BaseModel
    event: LogEvent
    total: ItemCount


@step
def build_extension_report(
    programs: Programs, splits: SplitReport, target: ExtensionTarget
) -> ExtensionOutput:
    match target.study:
        case ExtensionStudy.PROFILES:
            report = evaluate_profiles(programs, splits, screen_senders(programs, splits))
            output = ExtensionOutput(
                profiles_report_path(),
                report,
                LogEvent.PROFILES_EVALUATED,
                ItemCount(len(report.rows)),
            )
        case ExtensionStudy.GENERALIZATION:
            report = evaluate_generalization(programs, splits, screen_senders(programs, splits))
            output = ExtensionOutput(
                generalization_report_path(),
                report,
                LogEvent.GENERALIZATION_EVALUATED,
                ItemCount(len(report.fault_rows)),
            )
        case ExtensionStudy.PERTURBATIONS:
            report = evaluate_perturbations(programs, splits, screen_senders(programs, splits))
            output = ExtensionOutput(
                perturbation_report_path(),
                report,
                LogEvent.PERTURBATIONS_EVALUATED,
                ItemCount(len(report.rows)),
            )
        case ExtensionStudy.DRIFT:
            report = evaluate_drift(programs, splits, screen_senders(programs, splits))
            output = ExtensionOutput(
                drift_report_path(),
                report,
                LogEvent.DRIFT_EVALUATED,
                ItemCount(len(report.policy_rows)),
            )
        case ExtensionStudy.CALIBRATION:
            report = evaluate_calibration_curve(programs, splits, screen_senders(programs, splits))
            output = ExtensionOutput(
                calibration_curve_report_path(),
                report,
                LogEvent.CALIBRATION_CURVE_EVALUATED,
                ItemCount(len(report.rows)),
            )
        case ExtensionStudy.EXTERNAL:
            chosen = ExternalDataset.TON_IOT if target.dataset is None else target.dataset
            report = evaluate_external(programs, splits, screen_senders(programs, splits), chosen)
            output = ExtensionOutput(
                external_report_path(chosen),
                report,
                LogEvent.EXTERNAL_EVALUATED,
                ItemCount(len(report.rows)),
            )
        case ExtensionStudy.REPLICATE:
            report = evaluate_replication(programs, splits, target.cohort)
            output = ExtensionOutput(
                replicate_report_path(report.target),
                report,
                LogEvent.REPLICATION_EVALUATED,
                ItemCount(len(report.rows)),
            )
    return output
