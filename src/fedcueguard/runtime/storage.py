import hashlib
from pathlib import Path
from tempfile import NamedTemporaryFile

from pydantic import BaseModel

from fedcueguard.runtime.logs import step
from fedcueguard.types import DigestAlgorithm, FileDigest, TextEncoding


@step
def file_digest(path: Path) -> FileDigest:
    with path.open("rb") as handle:
        return FileDigest(hashlib.file_digest(handle, DigestAlgorithm.SHA256).hexdigest())


@step
def write_record(path: Path, record: BaseModel) -> None:
    payload = record.model_dump_json()
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        partial = Path(handle.name)
    try:
        partial.write_text(payload, encoding=TextEncoding.UTF8)
        partial.replace(path)
    finally:
        partial.unlink(missing_ok=True)
