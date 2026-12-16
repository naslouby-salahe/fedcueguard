from fedcueguard.config import DataConfig
from fedcueguard.paths import development_file
from fedcueguard.runtime.logs import stage
from fedcueguard.runtime.parallel import in_parallel
from fedcueguard.runtime.storage import file_digest
from fedcueguard.types import ComputeProfile, DataIntegrityError, OperationName


@stage
def verify_development_data(config: DataConfig, compute: ComputeProfile) -> None:
    paths = [development_file(config.dataset, entry.name) for entry in config.development_files]
    missing = [path for path in paths if not path.is_file()]
    if missing:
        raise DataIntegrityError(f"Development files are missing: {missing}")
    label = OperationName(file_digest.__qualname__)
    digests = in_parallel(file_digest, paths, compute, label)
    for entry, path, digest in zip(config.development_files, paths, digests, strict=True):
        if digest != entry.sha256:
            raise DataIntegrityError(f"Digest mismatch: {path}")
