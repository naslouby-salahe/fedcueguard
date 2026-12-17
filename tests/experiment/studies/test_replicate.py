import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
from typer.testing import CliRunner

from fedcueguard.cli import app
from fedcueguard.config import load_config, study_config
from fedcueguard.evaluation.studies.extensions.replicate import ReplicateReport
from fedcueguard.paths import replicate_report_path
from fedcueguard.types import FileName, LogEvent, ReplicateMode
from tests.support.tables import write_signed_tables


def _write_synthetic_cohort(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    per = study_config().contract.windows_per_program
    count = 32
    arches = ["arm", "mips", "mipsel", "x86"]
    hashes = [f"{idx:031x}0" for idx in range(count)]
    prog_arches = [arches[idx % 4] for idx in range(count)]
    families = ["Benign" if idx % 2 == 0 else "Mirai" for idx in range(count)]
    rng = np.random.default_rng(11)
    n_cols = len(study_config().contract.network_columns)
    hosts = np.zeros((count, 6), dtype=np.float64)
    for idx, fam in enumerate(families):
        hosts[idx, 0 if fam == "Benign" else 1] = 1.0
    windows = np.zeros((count * per, n_cols), dtype=np.float32)
    for idx, fam in enumerate(families):
        if fam != "Benign":
            windows[idx * per : (idx + 1) * per, 0] = 3.0
    np.savez(
        directory / "programs.npz",
        md5=np.array(hashes),
        arch=np.array(prog_arches),
        family=np.array(families),
        X=rng.normal(size=(count, 6)).astype(np.float64),
        Hs=hosts,
    )
    np.savez(
        directory / "windows.npz",
        W=windows,
        who=np.repeat(np.arange(count, dtype=np.int64), per),
        length=np.full(count, per, dtype=np.int64),
    )
    (directory / "digests.json").write_text(
        json.dumps(
            {
                path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                for path in directory.glob("*.npz")
            }
        )
    )


def test_replicate_study_supports_split_development_and_cohort(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_signed_tables(monkeypatch, {"alert_rate": 0.5})
    dev_res = CliRunner().invoke(app, ["replicate"])
    assert dev_res.exit_code == 0, dev_res.output
    assert LogEvent.REPLICATION_EVALUATED in dev_res.output
    dev_report = load_config(
        replicate_report_path(FileName(ReplicateMode.SPLIT_DEVELOPMENT)), ReplicateReport
    )
    assert dev_report.mode is ReplicateMode.SPLIT_DEVELOPMENT
    assert dev_report.rows

    cohort_dir = tmp_path / "external_cohort"
    _write_synthetic_cohort(cohort_dir)
    cohort_res = CliRunner().invoke(app, ["replicate", "--cohort", str(cohort_dir)])
    assert cohort_res.exit_code == 0, cohort_res.output
    assert LogEvent.REPLICATION_EVALUATED in cohort_res.output
    cohort_report = load_config(replicate_report_path(FileName(cohort_dir.name)), ReplicateReport)
    assert cohort_report.mode is ReplicateMode.COHORT
    assert cohort_report.rows

    assert all(row.supported_fits == row.evaluated_rotations for row in dev_report.rows)
    assert all(
        row.layouts_evaluated == row.supported_fits * study_config().compact.layouts
        for row in dev_report.rows
    )
    if dev_report.rows[0].supported_fits:
        assert dev_report.rows[0].upload_bytes is not None
        assert dev_report.rows[1].upload_bytes is not None
        assert dev_report.rows[0].upload_bytes > dev_report.rows[1].upload_bytes
