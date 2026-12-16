from collections.abc import Mapping
from enum import IntEnum, StrEnum
from typing import ClassVar, NewType

from pydantic import BaseModel, ConfigDict

DatasetName = NewType("DatasetName", str)
DeviceName = NewType("DeviceName", str)
DurationSeconds = NewType("DurationSeconds", float)
FailureDetail = NewType("FailureDetail", str)
FailureType = NewType("FailureType", str)
FileDigest = NewType("FileDigest", str)
FileName = NewType("FileName", str)
ByteCount = NewType("ByteCount", int)
CallCount = NewType("CallCount", int)
ItemCount = NewType("ItemCount", int)
WorkerCount = NewType("WorkerCount", int)
Gibibytes = NewType("Gibibytes", float)
Percent = NewType("Percent", float)
OperationName = NewType("OperationName", str)


class FedCueGuardError(Exception):
    pass


class ConfigurationError(FedCueGuardError):
    pass


class DataIntegrityError(FedCueGuardError):
    pass


class AcceleratorError(FedCueGuardError):
    pass


class FrozenRecord(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, extra="forbid")


class LogLevel(IntEnum):
    DEBUG = 10
    INFO = 20
    ERROR = 40


class Unit(IntEnum):
    BYTES_PER_GIBIBYTE = 1073741824
    DECADE = 10


class DeviceIndex(IntEnum):
    PRIMARY = 0


class TorchDevice(StrEnum):
    CUDA = "cuda"


class LoggerName(StrEnum):
    APPLICATION = "fedcueguard"


class LogFileFormat(StrEnum):
    RUN_STAMP = "%Y%m%dT%H%M%S%fZ.jsonl"


class LogVerbosity(StrEnum):
    INFO = "info"
    DEBUG = "debug"


class LogEvent(StrEnum):
    OPERATION_STARTED = "operation_started"
    OPERATION_FINISHED = "operation_finished"
    OPERATION_FAILED = "operation_failed"
    PROGRESS = "progress"
    CUDA_VERIFIED = "cuda_verified"
    RESOURCE_SAMPLE = "resource_sample"
    RESOURCE_SUMMARY = "resource_summary"
    RESOURCE_UNREADABLE = "resource_unreadable"


class LogField(StrEnum):
    OPERATION = "operation"
    SECONDS = "seconds"
    FAILURE_TYPE = "failure_type"
    DETAIL = "detail"
    DEVICE = "device"
    CALLS = "calls"
    DONE = "done"
    TOTAL = "total"
    CPU_PERCENT = "cpu_percent"
    MEMORY_GIB = "memory_gib"
    SYSTEM_MEMORY_PERCENT = "system_memory_percent"
    GPU_PERCENT = "gpu_percent"
    GPU_MEMORY_GIB = "gpu_memory_gib"


class LogTimestampFormat(StrEnum):
    ISO = "iso"


class DirectoryName(StrEnum):
    CONFIGS = "configs"
    DATA = "data"
    RAW = "raw"
    OUTPUTS = "outputs"
    LOGS = "logs"


class ArtifactName(StrEnum):
    DATA_CONFIG = "data.yaml"
    RUNTIME_CONFIG = "runtime.yaml"
    DOCTOR_REPORT = "doctor.json"


class ReservedPrefix(StrEnum):
    SEALED = "sealed"


class TextEncoding(StrEnum):
    UTF8 = "utf-8"


class DigestAlgorithm(StrEnum):
    SHA256 = "sha256"


type LogFields = Mapping[
    LogField,
    OperationName
    | DurationSeconds
    | FailureType
    | FailureDetail
    | CallCount
    | ItemCount
    | Percent
    | Gibibytes
    | DeviceName,
]
type ResourceReading = dict[LogField, Percent | Gibibytes]
