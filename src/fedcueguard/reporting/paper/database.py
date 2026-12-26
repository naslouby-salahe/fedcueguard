import platform
from pathlib import Path

import duckdb

from fedcueguard.config import replay_config_path, study_config, study_config_path
from fedcueguard.evaluation.studies.extensions.external import ExternalReport
from fedcueguard.experiment.adaptive.comparison import BaselineReport
from fedcueguard.experiment.adaptive.programs import ProgramReport
from fedcueguard.paths import (
    baseline_report_path,
    external_report_path,
    federated_report_path,
    forest_report_path,
    generalization_report_path,
    program_report_path,
    publication_file,
    publication_sql,
    residual_report_path,
    split_report_path,
    sql_source_name,
)
from fedcueguard.runtime.logs import stage, step
from fedcueguard.runtime.reuse import fingerprint
from fedcueguard.runtime.storage import file_digest, read_record
from fedcueguard.types import (
    DataIntegrityError,
    ExternalDataset,
    FileDigest,
    FileName,
    PaperFile,
    PaperSQL,
    TextEncoding,
)


@step
def run_statement(db: duckdb.DuckDBPyConnection, source: PaperSQL) -> None:
    try:
        db.execute(publication_sql(source).read_text(encoding=TextEncoding.UTF8))
    except duckdb.Error as error:
        raise DataIntegrityError(f"Invalid evidence in {source}: {error}") from error


def _validate() -> None:
    rules = study_config().baselines
    baseline = read_record(baseline_report_path(), BaselineReport)
    if (baseline.rounds, baseline.corruption) != (rules.rounds, rules.corruption):
        raise DataIntegrityError("Baseline settings changed since training")
    programs = read_record(program_report_path(), ProgramReport)
    if baseline.study != programs.host.study or baseline.study != fingerprint(study_config()):
        raise DataIntegrityError("Incompatible study fingerprints")
    if len(programs.population) != study_config().contract.programs:
        raise DataIntegrityError("Inconsistent program population")


def _sources() -> list[Path]:
    return [
        *(publication_file(item) for item in PaperFile),
        study_config_path(),
        replay_config_path(),
        program_report_path(),
        baseline_report_path(),
        split_report_path(),
        residual_report_path(),
        generalization_report_path(),
        forest_report_path(),
        federated_report_path(),
    ]


def _external() -> list[Path]:
    paths: list[Path] = []
    for dataset in ExternalDataset:
        path = external_report_path(dataset)
        if path.exists():
            report = read_record(path, ExternalReport)
            if report.dataset != dataset or not report.rows:
                raise DataIntegrityError(f"Invalid external report for {dataset}")
            paths.append(path)
    return paths


def inputs() -> dict[FileName, FileDigest]:
    files = {FileName(p.as_posix()): file_digest(p) for p in _sources() + _external()}
    return files | {sql_source_name(item): file_digest(publication_sql(item)) for item in PaperSQL}


def _load_external(db: duckdb.DuckDBPyConnection) -> None:
    if paths := _external():
        db.execute(
            "create temp table external_reports as select * from read_json_auto(?)",
            [[p.as_posix() for p in paths]],
        )
        run_statement(db, PaperSQL.EXTERNAL)


@stage
def prepare(db: duckdb.DuckDBPyConnection) -> dict[FileName, FileDigest]:
    sources = inputs()
    _validate()
    settings = study_config()
    db.execute("set threads=1")
    db.execute("set variable study=?", [settings.model_dump_json()])
    db.execute("set variable layout=?", [settings.compact.first_layout])
    db.execute("set variable minimum=?", [settings.evaluation.support_minimum])
    db.execute("set variable cap=?", [settings.compact.teacher_folds])
    db.execute("set variable host=?", [platform.machine()])
    run_statement(db, PaperSQL.EVIDENCE)
    run_statement(db, PaperSQL.TABLES)
    run_statement(db, PaperSQL.CHECKS)
    run_statement(db, PaperSQL.SUMMARIES)
    run_statement(db, PaperSQL.FIGURES)
    _load_external(db)
    db.execute("create table reproducibility_manifest (source varchar,sha256 varchar)")
    db.executemany("insert into reproducibility_manifest values (?,?)", list(sources.items()))
    return sources
