import math
from collections.abc import Mapping
from enum import Enum, IntEnum, StrEnum
from typing import Annotated, ClassVar, NewType, Self

import numpy as np
from annotated_types import MinLen
from numpy.typing import NDArray
from pydantic import BaseModel, ConfigDict, GetCoreSchemaHandler
from pydantic_core import CoreSchema, core_schema

DatasetName = NewType("DatasetName", str)
DeviceName = NewType("DeviceName", str)
FailureDetail = NewType("FailureDetail", str)
FailureType = NewType("FailureType", str)
FileDigest = NewType("FileDigest", str)
FileName = NewType("FileName", str)
OperationName = NewType("OperationName", str)
ProgramHash = NewType("ProgramHash", str)
LibraryVersion = NewType("LibraryVersion", str)
CommitId = NewType("CommitId", str)


class FedCueGuardError(Exception):
    pass


class InvalidValueError(FedCueGuardError, ValueError):
    pass


class FiniteFloat(float):
    lowest: ClassVar[float] = -math.inf
    highest: ClassVar[float] = math.inf

    def __new__(cls, value: float) -> Self:
        if not math.isfinite(value) or not cls.lowest <= value <= cls.highest:
            raise InvalidValueError(f"{cls.__name__} cannot be {value}")
        return super().__new__(cls, value)

    @classmethod
    def __get_pydantic_core_schema__(
        cls, _source: type[Self], handler: GetCoreSchemaHandler
    ) -> CoreSchema:
        return core_schema.no_info_after_validator_function(cls, handler(float))


class NonNegativeFloat(FiniteFloat):
    lowest: ClassVar[float] = 0


class PositiveFloat(FiniteFloat):
    lowest: ClassVar[float] = math.ulp(0)


class NonNegativeInt(int):
    lowest: ClassVar[int] = 0

    def __new__(cls, value: int) -> Self:
        if value % 1 or value < cls.lowest:
            raise InvalidValueError(f"{cls.__name__} cannot be {value}")
        return super().__new__(cls, value)

    @classmethod
    def __get_pydantic_core_schema__(
        cls, _source: type[Self], handler: GetCoreSchemaHandler
    ) -> CoreSchema:
        return core_schema.no_info_after_validator_function(cls, handler(int))


class PositiveInt(NonNegativeInt):
    lowest: ClassVar[int] = 1


class Switch(NonNegativeInt):
    def __new__(cls, value: int) -> Self:
        if value > 1:
            raise InvalidValueError(f"{cls.__name__} must be true or false, not {value}")
        return super().__new__(cls, value)


class ByteCount(NonNegativeInt):
    pass


class ItemCount(NonNegativeInt):
    pass


class Seed(NonNegativeInt):
    pass


class CallCount(NonNegativeInt):
    pass


class WorkerCount(PositiveInt):
    pass


class LogRetention(PositiveInt):
    pass


class DurationSeconds(NonNegativeFloat):
    pass


class IntervalSeconds(PositiveFloat):
    pass


class Gibibytes(NonNegativeFloat):
    pass


class Percent(NonNegativeFloat):
    highest: ClassVar[float] = 100


class Share(NonNegativeFloat):
    highest: ClassVar[float] = 1


class NormFloor(PositiveFloat):
    pass


class BlockRows(PositiveInt):
    pass


class WindowCount(PositiveInt):
    pass


class ProgramIndex(NonNegativeInt):
    pass


class TargetValue(FiniteFloat):
    pass


class ColumnIndex(NonNegativeInt):
    pass


class PassingRows(NonNegativeInt):
    pass


class PermutationCount(PositiveInt):
    pass


class TieTolerance(NonNegativeFloat):
    pass


class SpreadFloor(PositiveFloat):
    pass


class TrimDivisor(PositiveInt):
    pass


class FractionBits(PositiveInt):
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
    WARNING = 30
    ERROR = 40


class Membership(float, Enum):
    UNDECIDED = 0.5


class Unit(IntEnum):
    BYTES_PER_GIBIBYTE = 1073741824
    DECADE = 10


class DeviceIndex(IntEnum):
    PRIMARY = 0


class TorchDevice(StrEnum):
    CUDA = "cuda"


class Architecture(StrEnum):
    ARM = "arm"
    MIPS = "mips"
    MIPSEL = "mipsel"
    X86 = "x86"


class SplitRole(StrEnum):
    ADAPT = "adapt"
    CALIBRATION = "calibration"
    TEST = "test"


class TrafficFamily(StrEnum):
    BENIGN = "Benign"


class ArrayKey(StrEnum):
    HASH = "md5"
    ARCHITECTURE = "arch"
    FAMILY = "family"
    TRAFFIC = "X"
    SYSCALLS = "Hs"
    WINDOWS = "W"
    OWNER = "who"
    ROWS = "length"


class PermutationStatus(StrEnum):
    PASSED = "passed"
    REJECTED = "rejected"


class SciencePackage(StrEnum):
    DATASETS = "datasets"
    CORE = "core"
    EXPERIMENT = "experiment"


class CachedStage(StrEnum):
    SPLITS = "splits"
    SENDERS = "senders"
    TEACHING = "teaching"


class Library(StrEnum):
    NUMPY = "numpy"


class SourcePattern(StrEnum):
    PYTHON = "*.py"
    TYPES = "types.py"
    CACHED = "{key}.json"
    RUN_LOG = "*.jsonl"


class GitRecord(StrEnum):
    HEAD = "HEAD"
    PACKED_REFS = "packed-refs"
    SYMBOLIC = "ref: "


class PreparedTable(StrEnum):
    HASHES = "hashes.npy"
    ARCHITECTURES = "architectures.npy"
    FAMILIES = "families.npy"
    TRAFFIC = "traffic.npy"
    SYSCALLS = "syscalls.npy"
    WINDOWS = "windows.npy"
    PANEL_LENGTHS = "panel_lengths.npy"


class ExchangeSide(StrEnum):
    SENDER = "sender"
    RECEIVER = "receiver"


class TargetSource(StrEnum):
    PARTITION = "partition"
    NO_PEER = "no_accepted_peer"
    REJECTED = "partition_rejected"


class ContractField(StrEnum):
    PROGRAMS = "programs"
    BENIGN_PROGRAMS = "benign_programs"
    PANEL_LENGTHS = "panel_lengths_sha256"
    WINDOWS = "windows_sha256"
    SYSCALL_TOTALS = "syscall_totals_sha256"


class ReservedHashSuffix(StrEnum):
    HELD_OUT = "cdef"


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
    RUN_STARTED = "run_started"
    SENDERS_SCREENED = "senders_screened"
    TARGETS_BUILT = "targets_built"
    RESULT_REUSED = "result_reused"
    RESULT_UNREADABLE = "result_unreadable"
    CODE_HASHED = "code_hashed"
    TIMING = "operation_timing"
    RUN_FINISHED = "run_finished"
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
    PASSED = "passed"
    ACCEPTED = "accepted"
    FALLBACKS = "fallbacks"
    KEY = "key"
    COMMIT = "commit"
    CODE = "code"
    STUDY_CONFIG = "study_config"
    RUNTIME_CONFIG = "runtime_config"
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
    PREPARED = "prepared"
    OUTPUTS = "outputs"
    LOGS = "logs"
    CACHE = "cache"
    REPORTS = "reports"
    GIT = ".git"


class ArtifactName(StrEnum):
    STUDY_CONFIG = "study.yaml"
    RUNTIME_CONFIG = "runtime.yaml"
    DOCTOR_REPORT = "doctor.json"
    SPLIT_REPORT = "splits.json"
    PARTIAL_SUFFIX = ".partial"
    SCREEN_REPORT = "senders.json"
    TEACHING_REPORT = "teaching.json"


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
    | DeviceName
    | FileDigest
    | CommitId,
]
type ResourceReading = dict[LogField, Percent | Gibibytes]

type TableArrays = Mapping[PreparedTable, NDArray[np.generic]]
type FloatMatrix = NDArray[np.float64]
type FloatVector = NDArray[np.float64]
type IntVector = NDArray[np.int64]
type Components = tuple[tuple[ProgramIndex, ...], ...]
type RoleName = Architecture | SplitRole
type RoleMembers = Mapping[RoleName, tuple[ProgramHash, ...]]
type ManifestDigests = Mapping[
    Seed, Annotated[Mapping[Architecture, FileDigest], MinLen(len(Architecture))]
]


class Rotation(FrozenRecord):
    seed: Seed
    recipient: Architecture


class RotationLab(FrozenRecord):
    rotation: Rotation
    lab: Architecture
