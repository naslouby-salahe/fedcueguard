import hashlib
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager
from functools import cache
from importlib.metadata import version
from pathlib import Path

import numpy as np
from numpy.lib.format import open_memmap
from pydantic import ValidationError

from fedcueguard.config import runtime_settings, study_config
from fedcueguard.paths import cached_array_path, cached_result_path, source_files
from fedcueguard.runtime.logs import emit, step
from fedcueguard.runtime.storage import file_digest, write_array, write_record
from fedcueguard.types import (
    CachedStage,
    FailureDetail,
    FileDigest,
    FileName,
    FloatMatrix,
    FrozenRecord,
    Library,
    LibraryVersion,
    LogEvent,
    LogField,
    LogLevel,
    OperationName,
    SciencePackage,
    TextEncoding,
)


class _CodeState(FrozenRecord):
    sources: Mapping[FileName, FileDigest]
    numpy: LibraryVersion
    learner: LibraryVersion


def fingerprint(record: FrozenRecord) -> FileDigest:
    text = record.model_dump_json().encode(TextEncoding.UTF8)
    return FileDigest(hashlib.sha256(text).hexdigest())


@step
def sources_fingerprint(files: Mapping[FileName, Path]) -> FileDigest:
    sources = {name: file_digest(path) for name, path in sorted(files.items())}
    numpy = LibraryVersion(version(Library.NUMPY))
    return fingerprint(
        _CodeState(
            sources=sources, numpy=numpy, learner=LibraryVersion(version(Library.SCIKIT_LEARN))
        )
    )


@cache
def _snapshots() -> list[FileDigest]:
    return []


@contextmanager
def source_snapshot(digest: FileDigest) -> Generator[None]:
    active = _snapshots()
    active.append(digest)
    try:
        yield
    finally:
        _ = active.pop()


@step
def code_fingerprint(packages: tuple[SciencePackage, ...]) -> FileDigest | None:
    if not runtime_settings().hash_code:
        return None
    if active := _snapshots():
        return active[-1]
    files = source_files(SciencePackage.EVALUATION)
    for package in packages:
        files |= source_files(package)
    digest = sources_fingerprint(files)
    emit(LogLevel.INFO, LogEvent.CODE_HASHED, {LogField.KEY: digest})
    return digest


@step
def reuse[Record: FrozenRecord](
    kind: CachedStage, inputs: FrozenRecord, model: type[Record], compute: Callable[[], Record]
) -> Record:
    key = fingerprint(inputs)
    if kind not in (CachedStage.SPLITS, CachedStage.SENDERS):
        combined = (key + fingerprint(study_config())).encode(TextEncoding.UTF8)
        key = FileDigest(hashlib.sha256(combined).hexdigest())
    path = cached_result_path(kind, key)
    fields = {LogField.OPERATION: OperationName(kind), LogField.KEY: key}
    if path.is_file():
        try:
            record = model.model_validate_json(path.read_bytes())
        except ValidationError as error:
            detail = {LogField.DETAIL: FailureDetail(f"{path}: {error}")}
            emit(LogLevel.WARNING, LogEvent.RESULT_UNREADABLE, fields | detail)
        else:
            emit(LogLevel.INFO, LogEvent.RESULT_REUSED, fields)
            return record
    record = compute()
    write_record(path, record)
    return record


@step
def reuse_array(
    kind: CachedStage, inputs: FrozenRecord, compute: Callable[[], FloatMatrix]
) -> FloatMatrix:
    key = fingerprint(inputs)
    path = cached_array_path(kind, key)
    fields = {LogField.OPERATION: OperationName(kind), LogField.KEY: key}
    if path.is_file():
        try:
            array = np.asarray(open_memmap(path, mode="r"), dtype=np.float64)
        except (OSError, ValueError) as error:
            detail = {LogField.DETAIL: FailureDetail(f"{path}: {error}")}
            emit(LogLevel.WARNING, LogEvent.RESULT_UNREADABLE, fields | detail)
        else:
            emit(LogLevel.INFO, LogEvent.RESULT_REUSED, fields)
            return array
    array = compute()
    write_array(path, array)
    return array
