import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
from numpy.lib.npyio import NpzFile

from fedcueguard.config import study_config
from fedcueguard.datasets.cohort import load_cohort
from fedcueguard.types import DataIntegrityError


def _write_npz_pair(
    directory: Path,
    hashes: list[str],
    metadata: tuple[list[str], list[str]],
    windows: np.ndarray,
) -> None:
    architectures, families = metadata
    directory.mkdir(parents=True, exist_ok=True)
    count = len(hashes)
    per = len(windows) // count
    np.savez(
        directory / "programs.npz",
        md5=np.array(hashes),
        arch=np.array(architectures),
        family=np.array(families),
        X=np.ones((count, 4), dtype=np.float64),
        Hs=np.eye(count, 4, dtype=np.float64),
    )
    np.savez(
        directory / "windows.npz",
        W=windows.astype(np.float32),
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


def test_load_cohort_reads_valid_programs(tmp_path: Path) -> None:
    per = study_config().contract.windows_per_program
    hashes = [f"{idx:031x}0" for idx in range(4)]
    arches = ["arm", "mips", "mipsel", "x86"]
    families = ["Benign", "Mirai", "Benign", "Gafgyt"]
    windows = np.ones((4 * per, 39), dtype=np.float32)
    windows[: 2 * per, 0] = 0.0
    _write_npz_pair(tmp_path, hashes, (arches, families), windows)
    programs = load_cohort(tmp_path)
    assert len(programs.hashes) == 4
    assert len(programs.benign) == 2
    assert programs.windows.shape == (4 * per, 39)


def test_load_cohort_rejects_reserved_held_out_hashes(tmp_path: Path) -> None:
    per = study_config().contract.windows_per_program
    hashes = [f"{idx:031x}c" for idx in range(4)]
    _write_npz_pair(
        tmp_path,
        hashes,
        (["arm", "mips", "mipsel", "x86"], ["Benign", "Mirai", "Benign", "Gafgyt"]),
        np.ones((4 * per, 39), dtype=np.float32),
    )
    with pytest.raises(DataIntegrityError, match="reserved"):
        load_cohort(tmp_path)


def test_load_cohort_rejects_missing_or_mismatched_archives(tmp_path: Path) -> None:
    with pytest.raises(DataIntegrityError):
        load_cohort(tmp_path / "missing")
    per = study_config().contract.windows_per_program
    hashes = [f"{idx:031x}0" for idx in range(3)]
    _write_npz_pair(
        tmp_path,
        hashes,
        (["arm", "mips", "mipsel"], ["Benign", "Mirai", "Benign"]),
        np.ones((3 * per, 39), dtype=np.float32),
    )
    with (
        (tmp_path / "programs.npz").open("rb") as handle,
        NpzFile(handle, allow_pickle=False) as raw,
    ):
        md5 = np.asarray(raw["md5"], dtype=np.str_)
        arch = np.asarray(raw["arch"], dtype=np.str_)
    np.savez(tmp_path / "programs.npz", md5=md5, arch=arch)
    with pytest.raises(DataIntegrityError):
        load_cohort(tmp_path)


def test_cohort_digest_failure(tmp_path: Path) -> None:
    _write_npz_pair(tmp_path, ["a" * 32], (["arm"], ["Benign"]), np.ones((16, 39)))
    (tmp_path / "windows.npz").write_bytes((tmp_path / "windows.npz").read_bytes() + b"x")
    with pytest.raises(DataIntegrityError, match="Digest mismatch"):
        load_cohort(tmp_path)
