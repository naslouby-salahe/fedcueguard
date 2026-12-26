from pathlib import Path

import duckdb

from fedcueguard.datasets.programs import verify_development_data
from fedcueguard.experiment.replay import controls, fixed_tests, isolated, transfer
from fedcueguard.paths import evidence_file, study_table
from fedcueguard.reporting.paper.database import run_statement
from fedcueguard.reporting.paper.study_charts import draw
from fedcueguard.runtime.logs import stage
from fedcueguard.types import DirectoryName, EvidenceFile, Extension, PaperSQL, StudyTable, Switch


@stage
def replay_study(root: Path, db: duckdb.DuckDBPyConnection, external: Switch) -> None:
    _ = verify_development_data()
    (root / DirectoryName.EVIDENCE).mkdir()
    controls.replay(root)
    isolated.replay(root)
    transfer.replay(root)
    fixed_tests.replay(root)
    for name in EvidenceFile:
        db.read_csv(evidence_file(root, name).as_posix()).create_view(
            name.removesuffix(Extension.CSV)
        )
    run_statement(db, PaperSQL.STUDY)
    (root / DirectoryName.TABLES / DirectoryName.STUDY).mkdir()
    for table in StudyTable:
        if table is StudyTable.EXTERNAL and not external:
            continue
        view = (
            "external_comparison"
            if table is StudyTable.EXTERNAL
            else table.removesuffix(Extension.CSV)
        )
        db.table(view).write_csv(study_table(root, table).as_posix(), header=True)
    (root / DirectoryName.FIGURES / DirectoryName.STUDY).mkdir()
    draw(root, db)
