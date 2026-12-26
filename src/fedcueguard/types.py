import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from enum import Enum, IntEnum, StrEnum
from pathlib import Path
from typing import Annotated, ClassVar, NewType, Self

import numpy as np
from annotated_types import MinLen
from numpy.typing import NDArray
from pydantic import BaseModel, ConfigDict, GetCoreSchemaHandler, StringConstraints, model_validator
from pydantic_core import CoreSchema, core_schema

DatasetName = NewType("DatasetName", str)
DeviceName = NewType("DeviceName", str)
FailureDetail = NewType("FailureDetail", str)
FailureType = NewType("FailureType", str)
FileDigest = NewType("FileDigest", str)
FileName = NewType("FileName", str)
OperationName = NewType("OperationName", str)
ProgramHash = NewType("ProgramHash", str)
ColumnName = NewType("ColumnName", str)
TableText = NewType("TableText", str)
VariantLabel = NewType("VariantLabel", str)
FamilyLabel = NewType("FamilyLabel", str)
LibraryVersion = NewType("LibraryVersion", str)
CommitId = NewType("CommitId", str)
CommandName = NewType("CommandName", str)
CsvToken = NewType("CsvToken", str)
CsvHeader = NewType("CsvHeader", str)
MaskBytes = NewType("MaskBytes", bytes)
PlaneBytes = NewType("PlaneBytes", bytes)
UploadBytes = NewType("UploadBytes", bytes)
DetectorBytes = NewType("DetectorBytes", bytes)
TreeBytes = NewType("TreeBytes", bytes)
SchemaBytes = NewType("SchemaBytes", bytes)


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


class NodeIndex(NonNegativeInt):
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


class Microseconds(NonNegativeFloat):
    pass


class RegularizationScale(PositiveFloat):
    pass


class EvidenceHorizon(NonNegativeFloat):
    pass


class HorizonLimit(PositiveFloat):
    pass


class Measurement(NonNegativeFloat):
    pass


class SignedMeasurement(FiniteFloat):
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


class ScoreValue(FiniteFloat):
    pass


class CoverageDifference(FiniteFloat):
    lowest: ClassVar[float] = -1
    highest: ClassVar[float] = 1


class TreeCount(PositiveInt):
    pass


class LeafWindows(PositiveInt):
    pass


class SupportMinimum(PositiveInt):
    pass


class ColumnIndex(NonNegativeInt):
    pass


class ThresholdValue(FiniteFloat):
    pass


class StabilityPenalty(NonNegativeFloat):
    pass


class UtilityMargin(NonNegativeFloat):
    pass


class TopkDivisor(PositiveInt):
    pass


class MinTopk(PositiveInt):
    pass


class QuantileCount(PositiveInt):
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


class ProtocolError(FedCueGuardError):
    pass


class PlaneCount(PositiveInt):
    pass


class Repetition(NonNegativeInt):
    pass


class SiteIndex(NonNegativeInt):
    pass


class CellBits(PositiveInt):
    pass


class CycleCount(PositiveInt):
    pass


class RepeatCount(PositiveInt):
    pass


class LayoutCount(PositiveInt):
    pass


class LevelBits(PositiveInt):
    pass


class FoldCount(PositiveInt):
    pass


class LeafCap(PositiveInt):
    pass


class Smoothing(PositiveFloat):
    pass


class ScaleFloor(PositiveFloat):
    pass


class RestartCount(PositiveInt):
    pass


class CosineCount(PositiveInt):
    pass


class RoundCount(PositiveInt):
    pass


class StepCount(PositiveInt):
    pass


class Penalty(PositiveFloat):
    pass


class ClipLimit(PositiveFloat):
    pass


class ScaleFactor(PositiveFloat):
    pass


class StepSize(PositiveFloat):
    pass


class SeedStride(PositiveInt):
    pass


class PairLimit(NonNegativeInt):
    pass


class PrivacyEpsilon(NonNegativeFloat):
    pass


class PrivacyDelta(PositiveFloat):
    highest: ClassVar[float] = 1


class NoiseScale(NonNegativeFloat):
    pass


class L2Sensitivity(NonNegativeFloat):
    pass


class DecayFactor(Share):
    pass


class MixtureShare(Share):
    pass


class DropoutRate(Share):
    pass


class EpisodeSeconds(PositiveInt):
    pass


class CommandVocab(PositiveInt):
    pass


class ClusterFolds(PositiveInt):
    pass


class SampleCap(PositiveInt):
    pass


class SiteCount(PositiveInt):
    pass


class EpisodeIndex(NonNegativeInt):
    pass


class FoldIndex(NonNegativeInt):
    pass


class ReplicateMode(StrEnum):
    SPLIT_DEVELOPMENT = "split_development"
    COHORT = "cohort"


class ExtensionStudy(StrEnum):
    PROFILES = "profiles"
    GENERALIZATION = "generalization"
    PERTURBATIONS = "perturbations"
    DRIFT = "drift"
    CALIBRATION = "calibration"
    EXTERNAL = "external"
    REPLICATE = "replicate"


class DedupMode(StrEnum):
    RAW = "raw"
    DEDUPLICATED = "deduplicated"


class Supervision(StrEnum):
    TRAFFIC = "traffic"
    HOST = "guarded_host"


class ExternalModelName(StrEnum):
    COMPACT_THREE_CYCLE_FLOAT32 = "compact_three_cycle_float32"
    COMPACT_TWO_CYCLE_UINT8 = "compact_two_cycle_uint8"
    COMPACT_THREE_CYCLE_WINDOW = "compact_three_cycle_window"
    REFERENCE_COMPACT = "reference_compact"
    REFERENCE_FOREST = "reference_forest"
    REFERENCE_ADAPTIVE = "reference_adaptive"
    REFERENCE_UNLABELED = "reference_unlabeled"
    COMPACT_ADAPTIVE = "compact_adaptive"
    COMPACT_ADAPTIVE_BOOSTED = "compact_adaptive_boosted"
    FOREST_SMALL_PAIR = "forest_small_pair"
    FOREST_FULL_DONOR = "forest_full_donor"


class ProfileKind(StrEnum):
    COMPACT_CYCLES = "compact_cycles"
    UPLOAD_PRECISION = "upload_precision"
    LOOKUP_39BIT = "lookup_39bit"
    NEGATIVE_MIXTURE = "negative_mixture"
    FEATURE_CUT = "feature_cut"


class EdgeModel(StrEnum):
    COMPACT_3C = "compact_3c"
    COMPACT_2C = "compact_2c"
    ADAPTIVE_3C = "adaptive_3c"
    FOREST_10 = "forest_10"
    FOREST_16 = "forest_16"


class FeatureCut(StrEnum):
    POSITIVE = "positive"
    MEDIAN = "median"
    QUARTILES = "quartiles"


class CalibrationPolicy(StrEnum):
    STATIC = "static"
    SLIDING_WINDOW = "sliding_window"
    EXPONENTIAL_DECAY = "exponential_decay"
    ADAPTIVE_CONFORMAL = "adaptive_conformal"


class CorruptionKind(StrEnum):
    SHUFFLE = "shuffle"
    SIGN_FLIP = "sign_flip"
    PARTIAL_SHUFFLE = "partial_shuffle"
    MISSING_SYSCALLS = "missing_syscalls"


class ExternalDataset(StrEnum):
    TON_IOT = "ton_iot"
    CIC_IOT_2023 = "cic_iot_2023"
    CICIOMT_2024 = "ciciomt_2024"
    N_BAIOT = "n_baiot"
    GOTHAM_2025 = "gotham_2025"
    EDGE_IIOTSET = "edge_iiotset"
    HITL = "hitl_iot"
    CIC_IOT_DIAD_2024 = "cic_iot_diad_2024"


class ExternalDirectory(StrEnum):
    TON_IOT = "TON-IoT"
    CIC_IOT_2023 = "CIC_IOT_Dataset2023"
    CICIOMT_2024 = "CICIoMT2024"
    N_BAIOT = "N-BaIoT"
    GOTHAM_2025 = "Gotham2025"
    EDGE_IIOTSET = "Edge-IIoTset"
    HITL = "HITL-IoT"
    CIC_IOT_DIAD_2024 = "CIC_IoT_DIAD_2024"


class ExternalSubdir(StrEnum):
    TON_PROCESSED = "Processed_datasets"
    TON_LINUX = "Processed_Linux_dataset"
    TON_NETWORK = "Processed_Network_dataset"
    CICIOT_CSV = "CSV"
    CICIOT_MERGED = "MERGED_CSV"
    CICIOMT_WIFI = "WiFI_and_MQTT"
    CICIOMT_ATTACKS = "attacks"
    CICIOMT_CSV = "CSV"
    TRAIN = "train"
    TEST = "test"
    GOTHAM_EXTRACTED = "extracted"
    GOTHAM_PROCESSED = "processed"
    EDGE_INNER = "Edge-IIoTset dataset"
    EDGE_NORMAL = "Normal traffic"
    EDGE_ATTACK = "Attack traffic"
    NBAIOT_MIRAI = "mirai_attacks"
    NBAIOT_GAFGYT = "gafgyt_attacks"
    NBAIOT_BENIGN_FILE = "benign_traffic.csv"
    HITL_FILE = "HITL-IoT_dataset.csv"
    DIAD_FLOW = "Anomaly Detection - Flow Based features"


class ExternalGlob(StrEnum):
    TON_LINUX = "Linux_process_*.csv"
    TON_NETWORK = "Network_dataset_*.csv"
    CICIOT_MERGED = "Merged*.csv"
    GOTHAM_CSV = "iotsim-*.csv"
    CSV = "*.csv"


class NbaiotAttack(StrEnum):
    SYN = "syn"
    UDP = "udp"
    UDPPLAIN = "udpplain"
    ACK = "ack"
    TCP = "tcp"
    SCAN = "scan"


class HitlFeature(StrEnum):
    SIZE = "packet_size"
    TTL = "ttl"
    SOURCE = "src_port"
    DESTINATION = "dst_port"
    DURATION = "duration"
    SENT = "bytes_sent"
    RECEIVED = "bytes_received"
    RATIO = "bytes_ratio"
    RATE = "bytes_per_second"
    PACKETS = "packet_rate"


class HitlMetadata(StrEnum):
    TIME = "timestamp"
    LABEL = "is_attack"
    ATTACK = "True"
    BENIGN = "False"


class GothamLabel(StrEnum):
    BENIGN = "Benign"
    UNKNOWN = "Unknown"
    SCAN = "Scan"
    UDP_FLOOD = "UDP Flooding"
    ICMP_FLOOD = "ICMP Flooding"
    TCP_FLOOD = "TCP Flooding"
    MIRAI = "Mirai"


class GothamFeature(StrEnum):
    FRAME_LEN = "frame.len"
    IP_FLAGS = "ip.flags"
    IP_TTL = "ip.ttl"
    IP_PROTO = "ip.proto"
    IP_TOS = "ip.tos"
    TCP_SRC = "tcp.srcport"
    TCP_DST = "tcp.dstport"
    TCP_FLAGS = "tcp.flags"
    TCP_WINDOW = "tcp.window_size_value"
    TCP_SCALE = "tcp.window_size_scalefactor"
    TCP_PDU = "tcp.pdu.size"
    UDP_SRC = "udp.srcport"
    UDP_DST = "udp.dstport"


class EdgeAttack(StrEnum):
    NORMAL = "Normal"
    DDOS_UDP = "DDoS_UDP"
    DDOS_ICMP = "DDoS_ICMP"
    DDOS_TCP = "DDoS_TCP"
    DDOS_HTTP = "DDoS_HTTP"
    PORT_SCANNING = "Port_Scanning"
    VULNERABILITY_SCANNER = "Vulnerability_scanner"
    OS_FINGERPRINTING = "OS_Fingerprinting"
    MITM = "MITM"


class DiadAttack(StrEnum):
    BENIGN = "BenignTraffic"
    MIRAI = "Mirai-greeth_flood"
    SYN = "DoS-SYN_Flood"
    UDP = "DoS-UDP_Flood"
    DOS_TCP = "DoS-TCP_Flood"
    DOS_HTTP = "DoS-HTTP_Flood"
    DDOS_HTTP = "DDoS-HTTP_Flood"
    ACK_FRAGMENTATION = "DDoS-ACK_Fragmentation"
    ICMP_FLOOD = "DDoS-ICMP_Flood"
    ICMP_FRAGMENTATION = "DDoS-ICMP_Fragmentation"
    ARP_SPOOFING = "MITM-ArpSpoofing"
    VULNERABILITY_SCAN = "VulnerabilityScan"


class DiadTextColumn(StrEnum):
    FLOW_ID = "Flow ID"
    SRC_IP = "Src IP"
    DST_IP = "Dst IP"
    TIMESTAMP = "Timestamp"
    LABEL = "Label"


class EdgeTextColumn(StrEnum):
    FRAME_TIME = "frame.time"
    SRC_HOST = "ip.src_host"
    DST_HOST = "ip.dst_host"
    FILE_DATA = "http.file_data"
    URI_QUERY = "http.request.uri.query"
    METHOD = "http.request.method"
    REFERER = "http.referer"
    FULL_URI = "http.request.full_uri"
    VERSION = "http.request.version"
    TCP_OPTIONS = "tcp.options"
    TCP_PAYLOAD = "tcp.payload"
    TCP_CHECKSUM = "tcp.checksum"
    QUERY_NAME = "dns.qry.name"
    MQTT_MSG = "mqtt.msg"
    MQTT_PROTONAME = "mqtt.protoname"
    MQTT_TOPIC = "mqtt.topic"
    MQTT_DECODED = "mqtt.msg_decoded_as"
    ATTACK_LABEL = "Attack_label"
    ATTACK_TYPE = "Attack_type"


class TrafficBucket(StrEnum):
    BENIGN = "benign"
    MIRAI = "mirai"
    SYN_DOS = "syn_dos"
    UDP_DOS = "udp_dos"
    ICMP_DOS = "icmp_dos"
    TCP_DOS = "tcp_dos"
    MQTT = "mqtt"
    RECON = "recon"
    ARP = "arp"
    OTHER_ATTACK = "other_attack"


class ExternalCacheKey(StrEnum):
    COLUMNS = "columns"
    SITE_EPISODES = "site_episodes"
    BUCKETS = "buckets"
    LENGTHS = "lengths"
    WINDOWS = "windows"
    HOSTS = "hosts"
    CAL_WINDOWS = "cal_windows"
    CAL_LENGTHS = "cal_lengths"


class BucketToken(StrEnum):
    BENIGN = "BENIGN"
    NORMAL = "normal"
    DOS = "dos"
    DDOS = "ddos"
    MIRAI = "MIRAI"
    SYN = "SYN"
    UDP = "UDP"
    ICMP = "ICMP"
    MQTT = "MQTT"
    RECON = "RECON"
    ARP = "ARP"
    TCP = "TCP"
    PSHACK = "PSHACK"
    RSTFIN = "RSTFIN"
    ACK = "ACK"
    SLOWLORIS = "SLOWLORIS"


class CsvColumnAlias(StrEnum):
    TIME_TO_LIVE = "Time_To_Live"
    DURATION = "Duration"


class ZeekProtocol(StrEnum):
    TCP = "tcp"
    UDP = "udp"
    ICMP = "icmp"


class ZeekState(StrEnum):
    S0 = "S0"
    S1 = "S1"
    SF = "SF"
    REJ = "REJ"
    RSTO = "RSTO"
    RSTR = "RSTR"
    OTH = "OTH"
    SH = "SH"
    S2 = "S2"
    S3 = "S3"
    RSTRH = "RSTRH"
    SHR = "SHR"


class ZeekService(StrEnum):
    HTTP = "http"
    DNS = "dns"
    SSL = "ssl"
    SSH = "ssh"
    FTP = "ftp"
    SMB = "smb"
    NONE = "-"


class TonLinuxHeader(StrEnum):
    TS = "ts"
    TS_BOM = "\ufeffts"
    TRUN = "TRUN"
    TSLPU = "TSLPU"
    POLI = "POLI"
    RTPR = "RTPR"
    STATE = "State"
    CPU = "CPU"
    CMD = "CMD"


class TonNetworkHeader(StrEnum):
    PROTO = "proto"
    SERVICE = "service"
    DURATION = "duration"
    SRC_BYTES = "src_bytes"
    DST_BYTES = "dst_bytes"
    CONN_STATE = "conn_state"
    MISSED_BYTES = "missed_bytes"
    SRC_PKTS = "src_pkts"
    SRC_IP_BYTES = "src_ip_bytes"
    DST_PKTS = "dst_pkts"
    DST_IP_BYTES = "dst_ip_bytes"
    DNS_QUERY = "dns_query"
    SSL_VERSION = "ssl_version"
    HTTP_METHOD = "http_method"
    WEIRD_NAME = "weird_name"
    TYPE = "type"


class TonColumn(StrEnum):
    CONN_UNESTABLISHED = "conn_unestablished"
    DURATION = "duration"
    SRC_BYTES = "src_bytes"
    DST_BYTES = "dst_bytes"
    MISSED_BYTES = "missed_bytes"
    SRC_PKTS = "src_pkts"
    SRC_IP_BYTES = "src_ip_bytes"
    DST_PKTS = "dst_pkts"
    DST_IP_BYTES = "dst_ip_bytes"
    PROTO_TCP = "proto_tcp"
    PROTO_UDP = "proto_udp"
    PROTO_ICMP = "proto_icmp"
    STATE_S0 = "state_S0"
    STATE_S1 = "state_S1"
    STATE_SF = "state_SF"
    STATE_REJ = "state_REJ"
    STATE_RSTO = "state_RSTO"
    STATE_RSTR = "state_RSTR"
    STATE_OTH = "state_OTH"
    STATE_SH = "state_SH"
    STATE_S2 = "state_S2"
    STATE_S3 = "state_S3"
    STATE_RSTRH = "state_RSTRH"
    STATE_SHR = "state_SHR"
    SERVICE_HTTP = "service_http"
    SERVICE_DNS = "service_dns"
    SERVICE_SSL = "service_ssl"
    SERVICE_SSH = "service_ssh"
    SERVICE_FTP = "service_ftp"
    SERVICE_SMB = "service_smb"
    SERVICE_NONE = "service_-"
    DNS_ACTIVE = "dns_active"
    SSL_ACTIVE = "ssl_active"
    HTTP_ACTIVE = "http_active"
    WEIRD_ACTIVE = "weird_active"


class TonHostFlag(StrEnum):
    TRUN_POSITIVE = "trun_positive"
    CPU_POSITIVE = "cpu_positive"
    TSLPU_HIGH = "tslpu_high"
    STATE_RUNNING = "state_R"
    STATE_UNINTERRUPTIBLE = "state_D"
    STATE_ZOMBIE = "state_Z"
    POLICY_NON_NORMAL = "policy_non_norm"
    RTPR_SET = "rtpr_set"


class TonToken(StrEnum):
    RUNNING = "R"
    UNINTERRUPTIBLE = "D"
    ZOMBIE = "Z"
    NORMAL_POLICY = "norm"
    FLAG_NONE = "-"
    FLAG_NO = "N"
    FLAG_ZERO = "0"


class PackFormat(StrEnum):
    MASSES = "<dd"
    FOREST_HEADER = "<Hd"
    FOREST_NODE_LEN = "<I"
    WINDOW_SHAPE = "<II"
    FLOAT64_LE = "<f8"
    FLOAT32_LE = "<f4"
    ADAPTIVE_HEADER = "<HHHd"


class PrivacyConstant(float, Enum):
    GAUSSIAN_NUMERATOR = 1.25


class CueMode(StrEnum):
    SINGLE_COLUMN = "single_column"
    BENIGN_DEVIATION = "benign_deviation"
    MULTICUE_MAXZ = "multicue_maxz"
    ROBUST_DEVIATION = "robust_deviation"


class MeanBytes(NonNegativeFloat):
    pass


class MeanRounds(NonNegativeFloat):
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
    BYTES_PER_KIBIBYTE = 1024
    PERCENT = 100
    MICROSECONDS_PER_SECOND = 1000000
    BITS_PER_BYTE = 8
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
    LEARNING = "learning"
    PROTOCOL = "protocol"
    EVALUATION = "evaluation"
    STUDIES = "experiment/studies"


class CachedStage(StrEnum):
    SPLITS = "splits"
    SENDERS = "senders"
    TEACHING = "teaching"
    FITS = "fits"
    EXCHANGES = "exchanges"
    COMPACT = "compact"
    TARGETS = "rule_targets"
    FORESTS = "forests"
    BUDGET = "budget"
    FEDERATED = "federated"
    FAULTS = "faults"
    GUARDS = "guards"
    UNCERTAINTY = "uncertainty"
    SUBSETS = "subsets"
    ENRICHMENT = "enrichment"


class ComparisonRule(StrEnum):
    FEDCUEGUARD = "fedcueguard"
    LOCAL_GROUPING = "local_host_grouping"
    LARGEST_PEER = "largest_peer_only"
    LOCAL_RANKS = "local_traffic_ranks"
    TRAFFIC_SUMMARIES = "traffic_summaries"
    SHARED_ENSEMBLE = "shared_ensemble"


class TeachingRule(StrEnum):
    CUE = "cue"
    RANKS = "rank"
    LOCAL = "local"
    PEER = "peer"
    LARGEST = "one"
    DISTILL = "distill"
    INTERSECT = "intersect"
    SOFT = "soft"
    SOFT_LOCAL = "localsoft"
    HYBRID = "hybrid"
    DONOR = "donor"
    PAIR = "pair"


class TreeState(StrEnum):
    NODES = "nodes"
    LEAF_VALUES = "values"


class Contender(StrEnum):
    COMPACT = "compact"
    TWO_PEERS = "two_peers"
    LOCAL_HOST = "local_host"
    WINDOW = "window"
    VOTE = "vote"
    ABOVE_MEAN = "above_mean"
    SMALL_FOREST = "small_forest"
    FULL_FOREST = "full_forest"


class Contrast(StrEnum):
    COMPACT_VERSUS_SMALL_FOREST = "compact_versus_small_forest"
    HOST_VERSUS_TRAFFIC = "host_versus_traffic"
    EXPOSURE_VERSUS_WINDOW = "exposure_versus_window"
    EXTERNAL_VERSUS_LOCAL = "external_versus_local"
    ONE_VERSUS_TWO = "one_versus_two"
    COUNTS_VERSUS_SCORES = "counts_versus_scores"


class Learner(StrEnum):
    AVERAGED = "avg"
    SHARED_EXACT = "ridge"
    LOCAL_EXACT = "localfit"
    PRIVATE = "private"
    PRIVATE_AVERAGED = "privateavg"
    ADAPTED = "adapt"


class Pooling(StrEnum):
    INDIVIDUAL = "individual"
    SHARED = "fed"
    PERSONALIZED = "personal"
    POOLED = "all48"


class GroupRule(StrEnum):
    DONOR = "donor"
    ADAPTIVE_DONOR = "adaptive_donor"
    LOCAL_HOST = "local_host"
    TWO_MEANS = "two_means"
    ABOVE_MEAN = "above_mean"
    ABOVE_MEDIAN = "above_median"
    PRIVILEGED_TEACHER = "privileged_teacher"
    TRAFFIC_TEACHER = "traffic_teacher"
    BINARY_KMEANS = "binary_kmeans"
    CONTINUOUS_KMEANS = "continuous_kmeans"


class Accounting(StrEnum):
    EXPOSURE = "exposure"
    WINDOW = "window"
    VOTE = "vote"


class OperatingPoint(StrEnum):
    RANKING = "ranking"
    MARGINAL = "marginal"
    POPULATION_TAIL = "population_tail"


class Metric(StrEnum):
    MATCHED_COVERAGE = "matched_coverage"
    MATCHED_ANY_HIT = "matched_any_hit"
    WINDOW_COVERAGE = "window_coverage"
    ROC_AUC = "roc_auc"
    AVERAGE_PRECISION = "average_precision"
    FALSE_ALERTS = "false_alerts"
    COVERAGE = "coverage"
    ANY_HIT = "any_hit"


class ExchangePolicy(StrEnum):
    PROGRESSIVE = "progressive"
    ONE_SHOT_FULL = "one_shot_full"
    ONE_SHOT_SHORT = "one_shot_short"


class ReleaseFormat(StrEnum):
    GUARDED_RESIDUAL = "guarded-residual"
    GUARDED_RESIDUAL_WINDOW = "guarded-residual-window"
    RESIDUAL_WINDOW = "residual-window"
    TRAFFIC_SOFT_WINDOW = "traffic-soft-window"
    RESIDUAL = "residual"
    TRAFFIC_SOFT = "traffic-soft"
    CYCLIC = "cyclic-int8-v1"
    ADAPTIVE = "adaptive"
    LEAN = "lean"
    LEAN_BOOSTED = "lean-boosted"


class Comparison(StrEnum):
    STRICTLY_ABOVE = "strictly_above"


class Verdict(StrEnum):
    ALERT = "alert"
    CLEAR = "clear"
    ABSTAIN = "abstain"


class TableFormat(StrEnum):
    EMPHASIS = "!"
    DELIMITER = ","
    NEWLINE = "\n"
    NOT_AVAILABLE = "n/a"
    JOIN = "-"
    SCORE = "score"
    VERDICT = "verdict"


class WireField(StrEnum):
    MASK = "mask"
    PLANE = "plane"
    UPLOAD = "upload"
    DETECTOR = "detector"


class WireFormat(StrEnum):
    COUNT = "<u2"
    THRESHOLD = "<f8"
    SINGLE = "<f4"
    LEVEL = "i1"
    COLUMN = "u1"


class UploadPrecision(StrEnum):
    FLOAT32 = "float32"
    UINT16 = "uint16"
    UINT8 = "uint8"


class FeatureSampling(StrEnum):
    SQRT = "sqrt"


class Library(StrEnum):
    NUMPY = "numpy"
    SCIKIT_LEARN = "scikit-learn"


class SourcePattern(StrEnum):
    PYTHON = "*.py"
    TYPES = "types.py"
    CACHED = "{key}.json"
    CACHED_ARRAY = "{key}.npy"
    CACHE_NPZ = "{key}.npz"
    EDGE_WINDOWS = "windows_{tag}.bin"
    EDGE_MODEL = "{model}_{tag}.bin"
    EDGE_REFERENCE = "{model}_{tag}.ref"
    EDGE_META = "meta_{tag}.json"
    RUN_LOG = "*.jsonl"
    RELEASE = "seed{seed}_{recipient}"
    PROFILE_RELEASE = "{name}_{profile}"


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
    SOURCE_ORDER = "source_order.npy"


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
    DETECTORS_EVALUATED = "detectors_evaluated"
    RULE_SUMMARY = "rule_summary"
    EXCHANGES_COMPLETED = "exchanges_completed"
    COMPACT_EVALUATED = "compact_evaluated"
    FORESTS_EVALUATED = "forests_evaluated"
    BUDGET_EVALUATED = "budget_evaluated"
    FEDERATED_EVALUATED = "federated_evaluated"
    FAULTS_EVALUATED = "faults_evaluated"
    GUARDS_EVALUATED = "guards_evaluated"
    SENSITIVITY_EVALUATED = "sensitivity_evaluated"
    UNCERTAINTY_EVALUATED = "uncertainty_evaluated"
    SUBSETS_EVALUATED = "subsets_evaluated"
    ENRICHMENT_EVALUATED = "enrichment_evaluated"
    COSTS_MEASURED = "costs_measured"
    RESULTS_WRITTEN = "results_written"
    ATTRIBUTION_WRITTEN = "attribution_written"
    RELEASE_WRITTEN = "release_written"
    PREDICTIONS_WRITTEN = "predictions_written"
    EDGE_EXPORTED = "edge_exported"
    PROFILES_EVALUATED = "profiles_evaluated"
    GENERALIZATION_EVALUATED = "generalization_evaluated"
    PERTURBATIONS_EVALUATED = "perturbations_evaluated"
    DRIFT_EVALUATED = "drift_evaluated"
    CALIBRATION_CURVE_EVALUATED = "calibration_curve_evaluated"
    EXTERNAL_EVALUATED = "external_evaluated"
    REPLICATION_EVALUATED = "replication_evaluated"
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
    DRAWS = "draws"
    PASSED = "passed"
    ACCEPTED = "accepted"
    FALLBACKS = "fallbacks"
    SUPPORTED = "supported"
    RULE = "rule"
    POLICY = "policy"
    MEAN_BYTES = "mean_bytes"
    MEAN_ROUNDS = "mean_rounds"
    CALIBRATED_COVERAGE = "calibrated_coverage"
    FALSE_ALERTS = "false_alerts"
    MEAN_COVERAGE = "mean_coverage"
    WEAKEST_COVERAGE = "weakest_provider_coverage"
    KEY = "key"
    ALERTS = "alerts"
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
    PUBLICATION = "publication"
    PAPER_SQL = "reporting/paper/sql"
    SOURCE = "src"
    DATA = "data"
    RAW = "raw"
    PREPARED = "prepared"
    OUTPUTS = "outputs"
    LOGS = "logs"
    CACHE = "cache"
    RESULTS = "results"
    EVIDENCE = "evidence"
    STUDY = "study"
    FIGURES = "figures"
    TABLES = "tables"
    REPORTS = "reports"
    RELEASES = "releases"
    FEEDBACK = "feedback"
    EDGE = "edge"
    SHARED = "shared"
    REPLICATE = "replicate"
    GIT = ".git"


class ArtifactName(StrEnum):
    COHORT_DIGESTS = "digests.json"
    CACHE_DIGESTS = ".digests.json"
    STUDY_CONFIG = "study.yaml"
    REPLAY_CONFIG = "replay.yaml"
    RUNTIME_CONFIG = "runtime.yaml"
    DOCTOR_REPORT = "doctor.json"
    SPLIT_REPORT = "splits.json"
    PARTIAL_SUFFIX = ".partial"
    SCREEN_REPORT = "senders.json"
    TEACHING_REPORT = "teaching.json"
    EVALUATION_REPORT = "evaluation.json"
    EXCHANGE_REPORT = "exchange.json"
    RESIDUAL_REPORT = "residual.json"
    PROGRAM_REPORT = "programs.json"
    BASELINE_REPORT = "baselines.json"
    COMPACT_REPORT = "compact.json"
    FOREST_REPORT = "forests.json"
    BUDGET_REPORT = "budget.json"
    FEDERATED_REPORT = "federated.json"
    FAULT_REPORT = "faults.json"
    GUARD_REPORT = "guards.json"
    SENSITIVITY_REPORT = "sensitivity.json"
    UNCERTAINTY_REPORT = "uncertainty.json"
    SUBSET_REPORT = "subsets.json"
    ENRICHMENT_REPORT = "enrichment.json"
    COST_REPORT = "costs.json"
    ROTATION_METRICS = "rotation_metrics.csv"
    VARIANT_MEANS = "variant_means.csv"
    CONTRASTS = "contrasts.csv"
    UNCERTAINTY_INTERVALS = "uncertainty_intervals.csv"
    COST_TABLE = "costs.csv"
    ATTRIBUTION_REPORT = "attribution.json"
    EDGE_REPORT = "edge.json"
    PROFILES_REPORT = "profiles.json"
    GENERALIZATION_REPORT = "generalization.json"
    PERTURBATION_REPORT = "perturbations.json"
    DRIFT_REPORT = "drift.json"
    CALIBRATION_CURVE_REPORT = "calibration_curve.json"
    EXTERNAL_REPORT = "external.json"
    REPLICATE_REPORT = "replicate.json"
    PROGRAMS_ARCHIVE = "programs.npz"
    WINDOWS_ARCHIVE = "windows.npz"
    DETECTOR_FILE = "detector.bin"
    RELEASE_MANIFEST = "release.json"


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
    | Share
    | ComparisonRule
    | ExchangePolicy
    | MeanBytes
    | MeanRounds
    | Gibibytes
    | DeviceName
    | FileDigest
    | CommitId,
]
type ResourceReading = dict[LogField, Percent | Gibibytes]

type PositionRule = Callable[[Sequence[ColumnName]], list[ColumnIndex]]
type RuleTargets = Mapping[ComparisonRule, tuple[TargetValue, ...]]
type FitMetrics = Mapping[OperatingPoint, Mapping[Metric, Share | None]]
type FitMemo = dict[tuple[Architecture, tuple[TargetValue, ...]], FitMetrics]
type Means = Mapping[OperatingPoint, Mapping[Metric, Share]]
type Thresholds = Mapping[OperatingPoint, ScoreValue | None]
type TableArrays = Mapping[PreparedTable, NDArray[np.generic]]
type FloatMatrix = NDArray[np.float64]
type FloatVector = NDArray[np.float64]
type IntVector = NDArray[np.int64]
type Int8Vector = NDArray[np.int8]
type IntMatrix = NDArray[np.int64]
type BoolMatrix = NDArray[np.bool_]
type BoolVector = NDArray[np.bool_]
type WindowMatrix = NDArray[np.float32]
type Components = tuple[tuple[ProgramIndex, ...], ...]
type RoleName = Architecture | SplitRole
type RoleMembers = Mapping[RoleName, tuple[ProgramHash, ...]]
type ManifestDigests = Mapping[
    Seed, Annotated[Mapping[Architecture, FileDigest], MinLen(len(Architecture))]
]


class Rotation(FrozenRecord):
    seed: Seed
    recipient: Architecture


@dataclass(frozen=True, slots=True)
class PrefixPlan:
    rotation: Rotation
    layout: Repetition
    profile: ReleaseFormat


class RotationLab(FrozenRecord):
    rotation: Rotation
    lab: Architecture

    def recipient_position(self) -> ItemCount:
        return ItemCount(list(Architecture).index(self.rotation.recipient))

    def lab_position(self) -> ItemCount:
        trained = [lab for lab in Architecture if lab is not self.rotation.recipient]
        return ItemCount(trained.index(self.lab))


class CompactVariant(FrozenRecord):
    rule: GroupRule
    accounting: Accounting
    donors: ItemCount

    @model_validator(mode="after")
    def donors_only_for_the_donor_rule(self) -> Self:
        donor_rules = {GroupRule.DONOR, GroupRule.ADAPTIVE_DONOR}
        if (self.rule in donor_rules) != (self.donors > 0):
            raise ValueError("Only the donor rule names a positive number of donors")
        return self


class ForestSize(FrozenRecord):
    trees: TreeCount
    depth: BlockRows


class ForestVariant(FrozenRecord):
    rule: TeachingRule
    pooling: Pooling


class SubsetRule(StrEnum):
    LOCAL = "local"
    TRAFFIC = "net"
    DONOR = "one"
    ABOVE_MEAN = "sign"
    EXCHANGE = "two_sites"


class ProviderGroup(StrEnum):
    ALL = "all"
    ARM = "arm"
    OTHERS = "others"


class GuardFault(StrEnum):
    CLEAN = "clean"
    LARGER = "larger"
    SMALLER = "smaller"
    BOTH = "both"
    PROVIDER = "provider"


class GuardArm(StrEnum):
    SUM = "sum"
    ONE = "one"
    SUM_TEST = "sum_test"
    ONE_TEST = "one_test"
    INDIVIDUAL_TEST = "individual_test"
    RANK = "rank"
    SENDER_ONLY = "sender_only"
    BOTH_CHECKS = "both_checks"


class SubsetVariant(FrozenRecord):
    sites: tuple[SiteIndex, ...]
    rule: SubsetRule


class ResultStudy(StrEnum):
    COMPACT = "compact"
    FORESTS = "forests"
    BUDGET = "budget"
    FEDERATED = "federated"
    SUBSETS = "subsets"
    ENRICHMENT = "enrichment"


class RowField(StrEnum):
    STUDY = "study"
    VARIANT = "variant"
    SEED = "seed"
    RECIPIENT = "recipient"
    SUPPORTED = "supported"
    FITS = "within_rotation_count"


class GainColumn(StrEnum):
    NAME = "name"
    MEAN = "mean_difference"
    MEDIAN = "median_difference"
    WINS = "wins"
    LOSSES = "losses"
    TIES = "ties"


class IntervalColumn(StrEnum):
    GROUP = "group"
    COMPARATOR = "comparator"
    FITS = "fits"
    MEAN = "mean_difference"
    MEDIAN = "median_difference"
    LOWER = "lower"
    UPPER = "upper"


class CostQuantity(StrEnum):
    DETECTOR_BYTES = "detector_bytes"
    UPLOAD_BYTES = "upload_bytes"
    DECODED_BYTES = "decoded_bytes"
    WINDOW_MICROSECONDS = "window_microseconds"
    FIT_SECONDS = "fit_seconds"
    PROTOCOL_SECONDS = "protocol_seconds"


class SpreadColumn(StrEnum):
    QUANTITY = "quantity"
    SMALLEST = "smallest"
    MEDIAN = "median"
    MEAN = "mean"
    LARGEST = "largest"


class EnrichmentArm(StrEnum):
    TRAFFIC = "net"
    LOCAL = "localgate"
    EXTERNAL = "gate"
    MAJORITY = "majority"


class EnrichmentSeries(StrEnum):
    INITIAL = "initial"
    REPEAT = "repeat"


class EnrichmentVariant(FrozenRecord):
    series: EnrichmentSeries
    positives: ItemCount
    arm: EnrichmentArm


class FaultArm(StrEnum):
    UNGATED = "raw"
    SCREENED = "bad"


class FaultVariant(FrozenRecord):
    arm: FaultArm
    corrupted: ItemCount


class FederatedVariant(FrozenRecord):
    learner: Learner
    rule: TeachingRule


class BudgetVariant(FrozenRecord):
    rule: TeachingRule
    leaves: LeafCap | None


@dataclass(frozen=True, slots=True)
class Panels:
    windows: FloatMatrix
    lengths: IntVector


@dataclass(frozen=True, slots=True)
class Lesson:
    panels: Panels
    target: FloatVector


@dataclass(frozen=True, slots=True)
class ExternalSite:
    panels: Panels
    buckets: tuple[TrafficBucket, ...]
    hosts: FloatMatrix | None


@dataclass(frozen=True, slots=True)
class ExternalCohort:
    dataset: ExternalDataset
    columns: tuple[ColumnName, ...]
    sites: tuple[ExternalSite, ...]
    calibration: Panels | None


@dataclass(frozen=True, slots=True)
class ExtensionTarget:
    study: ExtensionStudy
    dataset: ExternalDataset | None
    cohort: Path | None


class ParquetInput(StrEnum):
    TRAFFIC = "pcap.parquet"
    RESOURCE = "sar.parquet"
    CALLS = "strace.parquet"


class ParquetField(StrEnum):
    HASH = "Hash"
    FAMILY = "MalwareFamily"
    UNKNOWN = "Unknown"
    PREFIX = "Call_"
    SELECT = "newselect"
    SEEK = "llseek"
    SEND = "send2"


type HostCounts = dict[ProgramHash, FloatVector]


class ProgramCase(StrEnum):
    STANDARD = "standard"
    EXCLUDED = "excluded"
    SCARCE = "scarce"


class ProxyFault(StrEnum):
    CLEAN = "clean"
    INDEPENDENT = "iid"
    CLUSTERED = "cluster"


class ProgramMethod(StrEnum):
    PLAIN = "plain"
    RESIDUAL = "residual"
    GUARDED = "guarded-residual"
    TRAFFIC = "traffic"


FigureBytes = NewType("FigureBytes", bytes)


class BaselineMethod(StrEnum):
    FOREST = "forest"
    AVG = "fedavg"
    PROX = "fedprox"
    DISTILL = "fedmd"
    MENTOR = "sentinel"


class ComparisonCase(StrEnum):
    CLEAN = "clean"
    EXCLUDED = "excluded"
    CORRUPTED = "iid10"


class LocalVote(StrEnum):
    EMPTY = "empty"
    CONSTANT = "constant"
    REVERSED = "nonpositive"
    WEAK = "weak"
    STRONG = "strong"


class PoolDecision(StrEnum):
    ACCEPT = "weighted"
    FALLBACK = "counts"
    CAP = "capped"


class PaperFile(StrEnum):
    CATALOG = "catalog.json"
    STUDY = "study.json"
    STYLE = "journal.mplstyle"


class PaperSQL(StrEnum):
    FIGURES = "figures.sql"
    SUMMARIES = "summaries.sql"
    EVIDENCE = "evidence.sql"
    TABLES = "tables.sql"
    CHECKS = "checks.sql"
    EXTERNAL = "external.sql"
    STUDY = "study.sql"


class Extension(StrEnum):
    PDF = ".pdf"
    SVG = ".svg"
    PNG = ".png"
    CSV = ".csv"
    TEX = ".tex"


class Geometry(StrEnum):
    STEP = "step"
    LINE = "line"
    DOT = "dot"
    STRIP = "strip"
    RANGE = "range"
    LINK = "link"
    MATRIX = "matrix"
    DRAWING = "drawing"


class Element(StrEnum):
    TEXT = "text"
    ARROW = "arrow"
    RULE = "rule"
    DOT = "dot"


class Ink(StrEnum):
    BLUE = "#164e82"
    RED = "#ac401f"
    BLACK = "#202532"
    GREY = "#637183"
    GRID = "#dbe0e5"


class Alignment(StrEnum):
    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"


class LabelWeight(StrEnum):
    REGULAR = "normal"
    BOLD = "bold"


class LineStyle(StrEnum):
    DASH = "--"
    NO_LINE = "none"


class AxisScale(StrEnum):
    LINEAR = "linear"
    LOG = "log"


class PublicationArea(StrEnum):
    METHOD = "methodology"
    DATA = "datasets"
    PERFORMANCE = "performance"
    STRESS = "robustness"
    TRANSFER = "generalization"
    CALIBRATION = "calibration"
    COST = "efficiency"


PaperLabel = NewType("PaperLabel", str)
RelationName = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$")]


class Coordinate(FiniteFloat):
    pass


type PaperRow = tuple[PaperLabel, ...]

type PointRow = tuple[Coordinate, Coordinate, PaperLabel, PaperLabel]


class ArrowOption(StrEnum):
    STYLE = "arrowstyle"
    WIDTH = "lw"
    INK = "color"


class ExportDate(StrEnum):
    PDF = "CreationDate"
    SVG = "Date"


class ProgramPartition(StrEnum):
    DEVELOPMENT = "development"
    COMPLEMENTARY = "complementary"


class TransferGroup(StrEnum):
    ALL = "all"
    DISTANT = "below99"
    FILE = "file"
    FIRST = "first"


class FitColumn(StrEnum):
    ROTATION = "rotation"
    CASE = "case"
    METHOD = "method"
    FAULT = "fault"
    DIGEST = "sha256"
    THRESHOLD = "threshold"


class EvidenceFile(StrEnum):
    CLEAN_CONTROLS = "clean_controls.csv"
    FIXED_TESTS = "fixed_tests.csv"
    ISOLATED_LABS = "isolated_labs.csv"
    LOW_NOISE = "low_noise.csv"
    PROXY_AGREEMENT = "proxy_agreement.csv"
    SMALL_FORESTS = "small_forests.csv"
    TRANSFER = "transfer.csv"
    UNCAPPED = "uncapped.csv"


class FitTable(StrEnum):
    BASELINE_FITS = "baseline_fits.csv"
    PROGRAM_FITS = "program_fits.csv"


class StudyFigure(StrEnum):
    COMMUNICATION_PERFORMANCE = "communication_performance.pdf"
    PAIRED_GAINS = "paired_gains.pdf"
    VOTE_SENSITIVITY = "vote_sensitivity.pdf"


class StudyTable(StrEnum):
    COMMUNICATION_PERFORMANCE = "communication_performance.csv"
    DETECTORS = "detectors.csv"
    EXTERNAL = "external.csv"
    FROZEN_TRANSFER = "frozen_transfer.csv"
    GROUPING = "grouping.csv"
    PAIRED_ALERTS = "paired_alerts.csv"
    PAIRED_GAINS = "paired_gains.csv"
    RECIPIENT_SUPPORT = "recipient_support.csv"
    VOTE_SENSITIVITY = "vote_sensitivity.csv"
    VOTE_TRIALS = "vote_trials.csv"


type PairedGainRow = tuple[PaperLabel, Coordinate, Coordinate, Coordinate, Coordinate]
type VotePlotRow = tuple[ProxyFault, Share, ItemCount, ItemCount, ItemCount, ItemCount, ItemCount]
type CommunicationRow = tuple[ProgramMethod | BaselineMethod, ItemCount, Coordinate, Share, Share]


class ControlPartition(StrEnum):
    PEER = "peer"
    LOCAL = "local"
    CUE = "cue"


class ControlStatistic(StrEnum):
    MIXED = "mixed"
    SHARE = "share"
    SEEN = "seen"


class IsolatedWeight(StrEnum):
    PLAIN = "plain"
    GUARDED = "guarded"


class PublicationScope(StrEnum):
    FULL = "full"
    REPORTS = "reports"
