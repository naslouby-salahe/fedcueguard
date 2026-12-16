import hashlib

from fedcueguard.paths import data_config_path, development_file
from fedcueguard.types import DatasetName, FileName

DATASET = DatasetName("sample")
PAYLOAD = b"paired telemetry"


def build_workspace(*names: str, payload: bytes = PAYLOAD) -> None:
    digest = hashlib.sha256(PAYLOAD).hexdigest()
    entries = "".join(f"  - name: {name}\n    sha256: {digest}\n" for name in names)
    config = data_config_path()
    config.parent.mkdir(parents=True)
    config.write_text(f"dataset: {DATASET}\ndevelopment_files:\n{entries}", encoding="utf-8")
    for name in names:
        target = development_file(DATASET, FileName(name))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
