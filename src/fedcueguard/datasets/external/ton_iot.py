import csv
import hashlib
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.datasets.external.parsing import (
    parse_finite_float,
    parse_minute_epoch,
    sanitize_episode,
)
from fedcueguard.paths import ton_iot_csv_files
from fedcueguard.runtime.logs import step
from fedcueguard.types import (
    BucketToken,
    ColumnName,
    CommandName,
    CsvToken,
    DataIntegrityError,
    EpisodeIndex,
    ExternalCohort,
    ExternalDataset,
    ExternalSite,
    FloatMatrix,
    ItemCount,
    Measurement,
    Panels,
    TextEncoding,
    TonColumn,
    TonHostFlag,
    TonLinuxHeader,
    TonNetworkHeader,
    TonToken,
    TrafficBucket,
    Unit,
    ZeekProtocol,
    ZeekService,
    ZeekState,
)


@dataclass(frozen=True, slots=True)
class _LinuxEpisodes:
    commands: dict[EpisodeIndex, set[CommandName]]
    flags: dict[EpisodeIndex, set[TonHostFlag]]
    vocab: dict[CommandName, ItemCount]


@dataclass(frozen=True, slots=True)
class _NetState:
    linux: _LinuxEpisodes
    rng: np.random.Generator
    win_buf: dict[EpisodeIndex, list[list[Measurement]]]
    key_buf: dict[EpisodeIndex, list[Measurement]]
    ep_types: dict[EpisodeIndex, Counter[CsvToken]]


@dataclass(frozen=True, slots=True)
class _NetEpisodes:
    episodes: list[EpisodeIndex]
    win_buf: dict[EpisodeIndex, list[list[Measurement]]]
    key_buf: dict[EpisodeIndex, list[Measurement]]
    ep_types: dict[EpisodeIndex, Counter[CsvToken]]


def _cell(row: Mapping[CsvToken, CsvToken], key: TonLinuxHeader | TonNetworkHeader) -> CsvToken:
    token = CsvToken(key)
    if token in row:
        return row[token]
    return CsvToken("")


def _episode_timestamp(row: Mapping[CsvToken, CsvToken]) -> EpisodeIndex | None:
    raw_ts = _cell(row, TonLinuxHeader.TS) or _cell(row, TonLinuxHeader.TS_BOM)
    return parse_minute_epoch(raw_ts, study_config().external.episode_seconds)


def _host_flags(row: Mapping[CsvToken, CsvToken]) -> set[TonHostFlag]:
    flags: set[TonHostFlag] = set()
    if parse_finite_float(_cell(row, TonLinuxHeader.TRUN)) > 0:
        flags.add(TonHostFlag.TRUN_POSITIVE)
    if parse_finite_float(_cell(row, TonLinuxHeader.CPU)) > 0:
        flags.add(TonHostFlag.CPU_POSITIVE)
    if parse_finite_float(_cell(row, TonLinuxHeader.TSLPU)) > Unit.DECADE:
        flags.add(TonHostFlag.TSLPU_HIGH)
    state = _cell(row, TonLinuxHeader.STATE).strip()
    state_flags = {
        TonToken.RUNNING: TonHostFlag.STATE_RUNNING,
        TonToken.UNINTERRUPTIBLE: TonHostFlag.STATE_UNINTERRUPTIBLE,
        TonToken.ZOMBIE: TonHostFlag.STATE_ZOMBIE,
    }
    if state in state_flags:
        flags.add(state_flags[TonToken(state)])
    if _cell(row, TonLinuxHeader.POLI).strip() != TonToken.NORMAL_POLICY:
        flags.add(TonHostFlag.POLICY_NON_NORMAL)
    if _cell(row, TonLinuxHeader.RTPR).strip() not in (
        TonToken.FLAG_NO,
        TonToken.FLAG_ZERO,
        TonToken.FLAG_NONE,
    ):
        flags.add(TonHostFlag.RTPR_SET)
    return flags


def _scan_linux_file(
    path: Path,
    cmd_counts: Counter[CommandName],
    commands: dict[EpisodeIndex, set[CommandName]],
    flags: dict[EpisodeIndex, set[TonHostFlag]],
) -> None:
    with path.open(encoding=TextEncoding.UTF8) as handle:
        for raw_row in csv.DictReader(handle):
            row = {
                CsvToken(k): CsvToken(v)
                for k, v in raw_row.items()
                if k is not None and v is not None
            }
            episode = _episode_timestamp(row)
            if episode is None:
                continue
            cmd = CommandName(_cell(row, TonLinuxHeader.CMD).strip())
            cmd_counts[cmd] += 1
            commands[episode].add(cmd)
            flags[episode] |= _host_flags(row)


def _read_linux_episodes() -> _LinuxEpisodes:
    linux_files, _ = ton_iot_csv_files()
    if not linux_files:
        raise DataIntegrityError("TON-IoT Linux telemetry CSV files are missing")
    vocab_limit = study_config().external.command_vocab
    cmd_counts: Counter[CommandName] = Counter()
    commands: dict[EpisodeIndex, set[CommandName]] = defaultdict(set)
    flags: dict[EpisodeIndex, set[TonHostFlag]] = defaultdict(set)
    for path in linux_files:
        _scan_linux_file(path, cmd_counts, commands, flags)
    vocab = {
        cmd: ItemCount(
            np.frombuffer(
                hashlib.sha256(cmd.encode(TextEncoding.UTF8)).digest(), dtype=np.uint64
            ).item(0)
            % vocab_limit
        )
        for cmd in cmd_counts
    }
    return _LinuxEpisodes(commands=commands, flags=flags, vocab=vocab)


def _one_hot(
    value: CsvToken, choices: Sequence[ZeekProtocol | ZeekState | ZeekService]
) -> list[Measurement]:
    return [Measurement(1.0) if value == item else Measurement(0.0) for item in choices]


def _network_vector(row: Mapping[CsvToken, CsvToken]) -> list[Measurement]:
    proto = CsvToken(_cell(row, TonNetworkHeader.PROTO).strip().lower())
    service = CsvToken(_cell(row, TonNetworkHeader.SERVICE).strip().lower())
    conn_state = CsvToken(_cell(row, TonNetworkHeader.CONN_STATE).strip().upper())
    unestablished = (ZeekState.S0, ZeekState.REJ, ZeekState.RSTO, ZeekState.RSTR)
    return [
        Measurement(1.0) if conn_state in unestablished else Measurement(0.0),
        parse_finite_float(_cell(row, TonNetworkHeader.DURATION)),
        parse_finite_float(_cell(row, TonNetworkHeader.SRC_BYTES)),
        parse_finite_float(_cell(row, TonNetworkHeader.DST_BYTES)),
        parse_finite_float(_cell(row, TonNetworkHeader.MISSED_BYTES)),
        parse_finite_float(_cell(row, TonNetworkHeader.SRC_PKTS)),
        parse_finite_float(_cell(row, TonNetworkHeader.SRC_IP_BYTES)),
        parse_finite_float(_cell(row, TonNetworkHeader.DST_PKTS)),
        parse_finite_float(_cell(row, TonNetworkHeader.DST_IP_BYTES)),
        *_one_hot(proto, tuple(ZeekProtocol)),
        *_one_hot(conn_state, tuple(ZeekState)),
        *_one_hot(service, tuple(ZeekService)),
        Measurement(_cell(row, TonNetworkHeader.DNS_QUERY).strip() != TonToken.FLAG_NONE),
        Measurement(_cell(row, TonNetworkHeader.SSL_VERSION).strip() != TonToken.FLAG_NONE),
        Measurement(_cell(row, TonNetworkHeader.HTTP_METHOD).strip() != TonToken.FLAG_NONE),
        Measurement(_cell(row, TonNetworkHeader.WEIRD_NAME).strip() != TonToken.FLAG_NONE),
    ]


def _bucket_label(types: Counter[CsvToken]) -> TrafficBucket:
    attacks = {key: count for key, count in types.items() if key != BucketToken.NORMAL}
    if not attacks:
        return TrafficBucket.BENIGN
    dominant = max(attacks, key=lambda name: attacks[name]).lower()
    if BucketToken.DOS in dominant or BucketToken.DDOS in dominant:
        return TrafficBucket.TCP_DOS
    return TrafficBucket.OTHER_ATTACK


def _reservoir_push(state: _NetState, row: Mapping[CsvToken, CsvToken]) -> None:
    episode = _episode_timestamp(row)
    if episode is None or episode not in state.linux.commands:
        return
    rules = study_config().external
    state.ep_types[episode][CsvToken(_cell(row, TonNetworkHeader.TYPE).strip())] += 1
    key = Measurement(state.rng.random())
    if len(state.win_buf[episode]) < rules.windows_per_episode:
        state.win_buf[episode].append(_network_vector(row))
        state.key_buf[episode].append(key)
        return
    worst = np.argmax(state.key_buf[episode]).item()
    if key < state.key_buf[episode][worst]:
        state.win_buf[episode][worst] = _network_vector(row)
        state.key_buf[episode][worst] = key


def _collect_network(linux: _LinuxEpisodes) -> _NetEpisodes:
    _, net_files = ton_iot_csv_files()
    if not net_files:
        raise DataIntegrityError("TON-IoT network CSV files are missing")
    state = _NetState(
        linux,
        np.random.default_rng(0),
        defaultdict(list),
        defaultdict(list),
        defaultdict(Counter),
    )
    for path in net_files:
        with path.open(encoding=TextEncoding.UTF8) as handle:
            for raw_row in csv.DictReader(handle):
                row = {
                    CsvToken(k): CsvToken(v)
                    for k, v in raw_row.items()
                    if k is not None and v is not None
                }
                _reservoir_push(state, row)
    return _NetEpisodes(sorted(state.win_buf), state.win_buf, state.key_buf, state.ep_types)


def _fill_host_row(
    hosts: FloatMatrix, row_index: ItemCount, linux: _LinuxEpisodes, episode: EpisodeIndex
) -> None:
    vocab_size = study_config().external.command_vocab
    for cmd in linux.commands[episode]:
        if cmd in linux.vocab:
            hosts[row_index, linux.vocab[cmd]] = 1
    flag_index = {flag: idx for idx, flag in enumerate(TonHostFlag)}
    for flag in linux.flags[episode]:
        hosts[row_index, vocab_size + flag_index[flag]] = 1


def _hosts_matrix(linux: _LinuxEpisodes, episodes: Sequence[EpisodeIndex]) -> FloatMatrix:
    vocab_size = study_config().external.command_vocab
    hosts = np.zeros((len(episodes), vocab_size + len(TonHostFlag)), dtype=np.float64)
    for idx, episode in enumerate(episodes):
        _fill_host_row(hosts, ItemCount(idx), linux, episode)
    return hosts


def _partition_sites(
    windows_list: Sequence[FloatMatrix],
    hosts: FloatMatrix,
    buckets: Sequence[TrafficBucket],
) -> tuple[ExternalSite, ...]:
    count = study_config().external.site_count
    rules = study_config().external
    width = rules.block_episodes
    indices: list[list[ItemCount]] = [[] for _ in range(count)]
    for block, start in enumerate(range(0, len(windows_list), width + rules.guard_episodes)):
        indices[block % count].extend(
            ItemCount(i) for i in range(start, min(start + width, len(windows_list)))
        )
    sites: list[ExternalSite] = []
    for chunk in indices:
        chunk_list = chunk
        if not chunk_list:
            raise DataIntegrityError("TON-IoT produced an empty site partition")
        site_win = np.vstack([windows_list[idx] for idx in chunk_list])
        site_len = np.array([len(windows_list[idx]) for idx in chunk_list], dtype=np.int64)
        site_hosts = hosts[chunk_list]
        site_buckets = tuple(buckets[idx] for idx in chunk_list)
        sites.append(ExternalSite(Panels(site_win, site_len), site_buckets, site_hosts))
    return tuple(sites)


@step
def build_ton_iot() -> ExternalCohort:
    linux = _read_linux_episodes()
    net = _collect_network(linux)
    if not net.episodes:
        raise DataIntegrityError("TON-IoT yielded zero matched host-network episodes")
    hosts = _hosts_matrix(linux, net.episodes)
    windows_list: list[FloatMatrix] = []
    buckets: list[TrafficBucket] = []
    for episode in net.episodes:
        order = np.argsort(net.key_buf[episode])
        ordered = [net.win_buf[episode][pos.item()] for pos in order.flat]
        windows_list.append(sanitize_episode(ordered))
        buckets.append(_bucket_label(net.ep_types[episode]))
    sites = _partition_sites(windows_list, hosts, buckets)
    columns = tuple(ColumnName(item) for item in TonColumn)
    return ExternalCohort(ExternalDataset.TON_IOT, columns, sites, None)
