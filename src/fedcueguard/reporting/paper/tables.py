from statistics import fmean

from fedcueguard.config import study_config
from fedcueguard.evaluation.studies.extensions.generalization import GeneralizationReport
from fedcueguard.evaluation.studies.federated import FederatedReport
from fedcueguard.evaluation.studies.forests import ForestReport
from fedcueguard.experiment.adaptive.comparison import BaselineReport
from fedcueguard.experiment.adaptive.programs import ProgramFit, ProgramReport, ProgramSummary
from fedcueguard.paths import (
    baseline_report_path,
    federated_report_path,
    forest_report_path,
    generalization_report_path,
    paper_table_path,
    program_report_path,
)
from fedcueguard.reporting.paper.figures import draw_figures
from fedcueguard.reporting.tables import federated_label, forest_label
from fedcueguard.runtime.logs import stage, step
from fedcueguard.runtime.storage import read_record, write_text
from fedcueguard.types import (
    ArtifactName,
    BaselineMethod,
    ComparisonCase,
    DataIntegrityError,
    ItemCount,
    Metric,
    OperatingPoint,
    ProgramCase,
    ProgramMethod,
    ProxyFault,
    Switch,
    TableFormat,
    TableText,
)


def _csv(lines: list[TableText]) -> TableText:
    return TableText(TableFormat.NEWLINE.join(lines) + TableFormat.NEWLINE)


def _program_rows(report: ProgramReport) -> TableText:
    lines = [
        TableText(
            "case,fault,rate,repeat,recipient,seed,method,cal,positive,"
            + "negative,coverage,fpr,first_window_hit,any_hit,reverse_coverage,"
            + "reverse_fpr,release,training_bytes,sha256"
        )
    ]
    for r in report.fits:
        c = r.condition
        lines.append(
            TableText(
                f"{c.case},{c.fault},{c.rate},{c.repeat},{r.rotation.recipient},"
                + f"{r.rotation.seed},{r.method},{r.calibration_runs},"
                + f"{r.positive_runs},{r.benign_runs},{r.coverage},{r.fpr},"
                + f"{r.first_window_hit},{r.any_hit},{r.reverse_coverage},"
                + f"{r.reverse_fpr},{r.detector_bytes},{r.training_bytes},"
                + f"{r.detector_sha256}"
            )
        )
    return _csv(lines)


def _group(report: ProgramReport, s: ProgramSummary) -> list[ProgramFit]:
    return [
        r
        for r in report.fits
        if r.method == s.method
        and r.condition.case == s.case
        and r.condition.fault == s.fault
        and r.condition.rate == s.rate
    ]


def _performance(report: ProgramReport) -> TableText:
    lines = [
        TableText(
            "case,fault,rate,method,rows,coverage,fpr,min_coverage,max_fpr,release,training_bytes"
        )
    ]
    for s in report.summaries:
        rows = _group(report, s)
        if len(rows) != s.fits:
            raise DataIntegrityError("Incorrect number of fits in program summary")
        coverage = fmean(r.coverage for r in rows)
        alerts = fmean(r.fpr for r in rows)
        low = min(r.coverage for r in rows)
        high = max(r.fpr for r in rows)
        if (coverage, alerts, low, high) != (s.coverage, s.fpr, s.minimum_coverage, s.worst_fpr):
            raise DataIntegrityError("Program metrics do not match the saved fits")
        size = fmean(r.detector_bytes for r in rows)
        wire = fmean(r.training_bytes for r in rows)
        lines.append(
            TableText(
                f"{s.case},{s.fault},{s.rate},{s.method},{len(rows)},{coverage},"
                + f"{alerts},{low},{high},{size},{wire}"
            )
        )
    return _csv(lines)


def _contrasts(report: ProgramReport) -> TableText:
    lines = [
        TableText(
            "case,fault,rate,pairs,same_plain,same_residual,wins,ties,losses,"
            + "delta_coverage,delta_fpr"
        )
    ]
    lookup = {(r.rotation, r.condition, r.method): r for r in report.fits}
    if len(lookup) != len(report.fits):
        raise DataIntegrityError("Duplicate program fit")
    for s in report.summaries:
        if s.method is not ProgramMethod.GUARDED:
            continue
        guarded = _group(report, s)
        pairs = [(r, lookup[r.rotation, r.condition, ProgramMethod.PLAIN]) for r in guarded]
        plain = sum(r.detector_sha256 == p.detector_sha256 for r, p in pairs)
        residual = sum(
            r.detector_sha256
            == lookup[r.rotation, r.condition, ProgramMethod.RESIDUAL].detector_sha256
            for r in guarded
        )
        lines.append(_gains(s, pairs, ItemCount(plain), ItemCount(residual)))
    return _csv(lines)


def _gains(
    s: ProgramSummary,
    pairs: list[tuple[ProgramFit, ProgramFit]],
    plain: ItemCount,
    residual: ItemCount,
) -> TableText:
    gains = [r.coverage - p.coverage for r, p in pairs]
    wins = sum(g > 0 for g in gains)
    losses = sum(g < 0 for g in gains)
    alerts = fmean(r.fpr - p.fpr for r, p in pairs)
    return TableText(
        f"{s.case},{s.fault},{s.rate},{len(pairs)},{plain},{residual},"
        + f"{wins},{gains.count(0)},{losses},{fmean(gains)},{alerts}"
    )


def _matched(r: ProgramFit, case: ComparisonCase) -> Switch:
    if r.method is not ProgramMethod.GUARDED or r.condition.repeat:
        return Switch(0)
    c = r.condition
    if case is ComparisonCase.CORRUPTED:
        return Switch(
            c.fault is ProxyFault.INDEPENDENT and c.rate == study_config().baselines.corruption
        )
    wanted = ProgramCase.EXCLUDED if case is ComparisonCase.EXCLUDED else ProgramCase.STANDARD
    return Switch(c.fault is ProxyFault.CLEAN and c.case == wanted)


def _paired_control(
    reference: BaselineReport,
    case: ComparisonCase,
    method: BaselineMethod,
    guarded: list[ProgramFit],
) -> TableText:
    rows = [n for n in reference.fits if n.case == case and n.method == method]
    expected = {r.rotation.model_dump_json() for r in guarded}
    actual = {n.rotation.model_dump_json() for n in rows}
    if expected != actual or len(rows) != len(expected):
        raise DataIntegrityError(f"Unpaired {method} rotations for {case}")
    return TableText(
        f"{case},{method},{len(rows)},{fmean(n.coverage for n in rows)},"
        + f"{fmean(n.fpr for n in rows)},{fmean(n.release for n in rows)}"
    )


def _comparison(report: ProgramReport, reference: BaselineReport) -> TableText:
    lines = [TableText("case,method,rows,coverage,fpr,release")]
    if (
        reference.rounds != study_config().baselines.rounds
        or reference.corruption != study_config().baselines.corruption
    ):
        raise DataIntegrityError("Baseline settings changed since training")
    for case in ComparisonCase:
        guarded = [r for r in report.fits if _matched(r, case)]
        if not guarded:
            raise DataIntegrityError(f"No matched program fits for {case}")
        lines.append(
            TableText(
                f"{case},guarded,{len(guarded)},"
                + f"{fmean(r.coverage for r in guarded)},{fmean(r.fpr for r in guarded)},"
                + f"{fmean(r.detector_bytes for r in guarded)}"
            )
        )
        lines.extend(_paired_control(reference, case, m, guarded) for m in BaselineMethod)
    return _csv(lines)


def _baseline_rows(reference: BaselineReport) -> TableText:
    lines = [TableText("case,method,recipient,seed,coverage,fpr,release,wire")]
    lines.extend(
        TableText(
            f"{n.case},{n.method},{n.rotation.recipient},{n.rotation.seed},"
            + f"{n.coverage},{n.fpr},{n.release},{n.wire}"
        )
        for n in reference.fits
    )
    return _csv(lines)


@step
def _references() -> TableText:
    forests = read_record(forest_report_path(), ForestReport)
    federated = read_record(federated_report_path(), FederatedReport)
    lines = [TableText("study,variant,rotations,coverage,fpr")]
    for f in forests.variants:
        values = f.means[OperatingPoint.POPULATION_TAIL]
        lines.append(
            TableText(
                f"forest,{forest_label(f.variant)},{forests.supported_fits},"
                + f"{values[Metric.COVERAGE]},{values[Metric.FALSE_ALERTS]}"
            )
        )
    for v in federated.variants:
        values = v.means[OperatingPoint.POPULATION_TAIL]
        lines.append(
            TableText(
                f"federated,{federated_label(v.variant)},"
                + f"{federated.supported_fits},{values[Metric.COVERAGE]},"
                + f"{values[Metric.FALSE_ALERTS]}"
            )
        )
    return _csv(lines)


@step
def _support() -> TableText:
    report = read_record(generalization_report_path(), GeneralizationReport)
    lines = [TableText("family,recipient,calibration,positive,negative,supported,coverage,fpr")]
    for row in report.lofo_rows:
        coverage = TableFormat.NOT_AVAILABLE if row.tail_coverage is None else row.tail_coverage
        alerts = TableFormat.NOT_AVAILABLE if row.false_alerts is None else row.false_alerts
        lines.append(
            TableText(
                f"{row.family},{row.recipient},{row.calibration_runs},"
                + f"{row.positive_runs},{row.benign_runs},{row.supported},{coverage},"
                + f"{alerts}"
            )
        )
    return _csv(lines)


@stage
def publish() -> None:
    report = read_record(program_report_path(), ProgramReport)
    reference = read_record(baseline_report_path(), BaselineReport)
    baselines = _comparison(report, reference)
    tables = {
        ArtifactName.PROGRAM_FITS: _program_rows(report),
        ArtifactName.BASELINE_FITS: _baseline_rows(reference),
        ArtifactName.MATCHED_BASELINES: baselines,
        ArtifactName.PERFORMANCE: _performance(report),
        ArtifactName.WEIGHTING: _contrasts(report),
        ArtifactName.SITE_CONTROLS: _references(),
        ArtifactName.FAMILY_SUPPORT: _support(),
    }
    draw_figures(report, baselines)
    for name, text in tables.items():
        write_text(paper_table_path(name), text)
