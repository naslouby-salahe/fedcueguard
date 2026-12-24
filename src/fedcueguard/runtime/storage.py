import hashlib
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, ValidationError

from fedcueguard.paths import partial_path
from fedcueguard.runtime.logs import stage, step
from fedcueguard.runtime.parallel import in_parallel
from fedcueguard.types import (
    DataIntegrityError,
    DetectorBytes,
    DigestAlgorithm,
    FailureDetail,
    FigureBytes,
    FileDigest,
    OperationName,
    TableText,
    TextEncoding,
)


@step
def file_digest(path: Path) -> FileDigest:
    with path.open("rb") as handle:
        return FileDigest(hashlib.file_digest(handle, DigestAlgorithm.SHA256).hexdigest())


@contextmanager
def _atomic(path: Path) -> Generator[Path]:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = partial_path(path)
    try:
        yield partial
        _ = partial.replace(path)
    finally:
        partial.unlink(missing_ok=True)


@step
def write_record(path: Path, record: BaseModel) -> None:
    payload = record.model_dump_json()
    with _atomic(path) as partial:
        _ = partial.write_text(payload, encoding=TextEncoding.UTF8)


@step
def read_record[Record: BaseModel](path: Path, model: type[Record]) -> Record:
    try:
        return model.model_validate_json(path.read_text(encoding=TextEncoding.UTF8))
    except (OSError, ValidationError) as error:
        raise DataIntegrityError(f"The record {path} cannot be read: {error}") from error


@step
def write_bytes(path: Path, data: DetectorBytes | FigureBytes) -> None:
    with _atomic(path) as partial:
        _ = partial.write_bytes(data)


@step
def write_text(path: Path, text: TableText) -> None:
    with _atomic(path) as partial:
        _ = partial.write_text(text, encoding=TextEncoding.UTF8)


@step
def write_array[Scalar: np.generic](path: Path, array: NDArray[Scalar]) -> None:
    with _atomic(path) as partial, partial.open("wb") as handle:
        np.save(handle, array, allow_pickle=False)


@stage
def require_digests(expected: Mapping[Path, FileDigest], remedy: FailureDetail) -> None:
    missing = [f"{path}" for path in expected if not path.is_file()]
    if missing:
        raise DataIntegrityError(f"Data files are missing: {missing}; {remedy}")
    paths = list(expected)
    digests = in_parallel(file_digest, paths, OperationName(file_digest.__qualname__))
    for path, digest in zip(paths, digests, strict=True):
        if digest != expected[path]:
            raise DataIntegrityError(f"Digest mismatch for {path}; {remedy}")
