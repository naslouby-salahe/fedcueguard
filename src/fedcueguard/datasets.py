from fedcueguard.config import DataConfig
from fedcueguard.logs import stage
from fedcueguard.paths import development_file
from fedcueguard.storage import file_digest
from fedcueguard.types import DataIntegrityError


@stage
def verify_development_data(config: DataConfig) -> None:
    for entry in config.development_files:
        path = development_file(config.dataset, entry.name)
        if not path.is_file():
            raise DataIntegrityError(f"Development file is missing: {path}")
        if file_digest(path) != entry.sha256:
            raise DataIntegrityError(f"Digest mismatch: {path}")
