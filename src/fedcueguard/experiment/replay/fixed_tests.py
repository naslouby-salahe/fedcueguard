from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from fedcueguard.config import replay_config
from fedcueguard.datasets.external.loader import load_external_dataset
from fedcueguard.evaluation.studies.extensions.external import ExternalReport, ExternalSplit
from fedcueguard.experiment.adaptive.transfer import LosoSite
from fedcueguard.experiment.replay.records import evidence_writer
from fedcueguard.experiment.studies.extensions.external import build_loso_site, fixed_scores
from fedcueguard.learning.calibration import calibration_thresholds
from fedcueguard.paths import external_report_path
from fedcueguard.runtime.logs import stage
from fedcueguard.runtime.storage import read_record
from fedcueguard.types import (
    CueMode,
    DataIntegrityError,
    EvidenceFile,
    ExternalDataset,
    ExternalModelName,
    FitColumn,
    FloatVector,
    OperatingPoint,
    Share,
    Supervision,
)

if TYPE_CHECKING:
    from _csv import Writer


def _verify(split: ExternalSplit, coverage: Share, fpr: Share) -> None:
    matches = [
        row
        for row in split.rows
        if row.cue is CueMode.MULTICUE_MAXZ
        and row.model is ExternalModelName.COMPACT_THREE_CYCLE_FLOAT32
        and row.supervision is Supervision.TRAFFIC
    ]
    if len(matches) != 1:
        raise DataIntegrityError(f"Expected one fixed test for recipient {split.recipient}")
    reference = matches[0]
    tolerance = replay_config().fixed_tolerance
    if (
        reference.tail_coverage is None
        or reference.tail_false_alerts is None
        or abs(reference.tail_coverage - coverage) >= tolerance
        or abs(reference.tail_false_alerts - fpr) >= tolerance
    ):
        raise DataIntegrityError(
            f"Fixed test differs for {reference.dataset}, recipient {split.recipient}"
        )


def _diagnose(writer: Writer, site: LosoSite, split: ExternalSplit) -> None:
    data = np.vstack([panel.windows for panel in site.train_panels])
    scores = fixed_scores(site)
    lengths = site.test_panel.lengths
    boundary = sum(lengths)
    calibration = scores[boundary:]
    sizes = site.cal_panel.lengths
    threshold = calibration_thresholds(calibration, sizes)[OperatingPoint.POPULATION_TAIL]
    if threshold is None:
        raise DataIntegrityError(f"Insufficient calibration for {site.cohort.dataset}")
    peaks: FloatVector = np.maximum.reduceat(calibration, np.cumsum(sizes) - sizes)
    attacks: FloatVector = scores[:boundary][np.repeat(~site.test_ben, lengths)]
    benign = np.maximum.reduceat(scores[:boundary], np.cumsum(lengths) - lengths)[site.test_ben]
    coverage = Share(np.mean(attacks > threshold).item())
    fpr = Share(np.mean(benign > threshold).item())
    _verify(split, coverage, fpr)
    writer.writerow(
        (
            site.cohort.dataset,
            split.recipient,
            data.shape[1],
            np.count_nonzero(np.any(data > 0, axis=0) & ~np.all(data > 0, axis=0)),
            len(np.unique(scores)),
            threshold,
            len(np.unique(peaks)),
            np.count_nonzero(np.equal(peaks, threshold)),
            np.count_nonzero(np.equal(attacks, threshold)),
            len(attacks),
            coverage,
            fpr,
        )
    )


@stage
def replay(root: Path) -> None:
    with evidence_writer(root, EvidenceFile.FIXED_TESTS) as writer:
        writer.writerow(
            (
                "dataset",
                "recipient",
                "columns",
                "varying",
                "unique_scores",
                FitColumn.THRESHOLD,
                "distinct_cal_peaks",
                "tied_cal_peaks",
                "tied_attack_windows",
                "attack_windows",
                "coverage",
                "fpr",
            )
        )
        for dataset in (
            ExternalDataset.N_BAIOT,
            ExternalDataset.HITL,
            ExternalDataset.CIC_IOT_DIAD_2024,
        ):
            path = external_report_path(dataset)
            if not path.exists():
                continue
            cohort = load_external_dataset(dataset)
            report = read_record(path, ExternalReport)
            if len(report.splits) != len(cohort.sites):
                raise DataIntegrityError(f"Missing fixed-test recipients for {dataset}")
            for split in report.splits:
                _diagnose(writer, build_loso_site(cohort, split.recipient), split)
