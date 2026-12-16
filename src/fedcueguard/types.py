from collections.abc import Mapping
from enum import IntEnum, StrEnum
from typing import ClassVar, NewType

from pydantic import BaseModel, ConfigDict

DatasetName = NewType("DatasetName", str)
DurationSeconds = NewType("DurationSeconds", float)
FailureDetail = NewType("FailureDetail", str)
FailureType = NewType("FailureType", str)
FileDigest = NewType("FileDigest", str)
FileName = NewType("FileName", str)
OperationName = NewType("OperationName", str)


class FedCueGuardError(Exception):
    pass


class ConfigurationError(FedCueGuardError):
    pass


class DataIntegrityError(FedCueGuardError):
    pass


class FrozenRecord(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, extra="forbid")


class ExitStatus(IntEnum):
    FAILURE = 1


class LogLevel(IntEnum):
    DEBUG = 10
    INFO = 20
    ERROR = 40


class LogVerbosity(StrEnum):
    INFO = "info"
    DEBUG = "debug"


class LogEvent(StrEnum):
    OPERATION_STARTED = "operation_started"
    OPERATION_FINISHED = "operation_finished"
    OPERATION_FAILED = "operation_failed"


class LogField(StrEnum):
    OPERATION = "operation"
    SECONDS = "seconds"
    FAILURE_TYPE = "failure_type"
    DETAIL = "detail"


class LogTimestampFormat(StrEnum):
    ISO = "iso"


class DirectoryName(StrEnum):
    CONFIGS = "configs"
    DATA = "data"
    RAW = "raw"
    OUTPUTS = "outputs"


class ArtifactName(StrEnum):
    DATA_CONFIG = "data.yaml"
    DOCTOR_REPORT = "doctor.json"


class ReservedPrefix(StrEnum):
    SEALED = "sealed"


class TextEncoding(StrEnum):
    UTF8 = "utf-8"


class DigestAlgorithm(StrEnum):
    SHA256 = "sha256"


type LogFields = Mapping[LogField, OperationName | DurationSeconds | FailureType | FailureDetail]
