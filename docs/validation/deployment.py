"""Constant-memory C edge streaming parity, cost, reset-fault, and drop-stress study."""

import hashlib
import json
import re
import struct
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from docs.validation.bundle import pack
from docs.validation.residual_host import distill_soft, fit_layout, site_targets

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import load_programs, verify_development_data
from fedcueguard.datasets.splits import reproduce_splits
from fedcueguard.experiment.compact import (
    CompactContext,
    layout_data,
    rotation_context,
    support_bytes,
)
from fedcueguard.experiment.screen import screen_senders
from fedcueguard.experiment.support import measure, passed_senders, rotation_support
from fedcueguard.learning.residual import prefix_running_mean
from fedcueguard.protocol.detector import Detector, detector_scores, encode_detector
from fedcueguard.types import ItemCount, Metric, OperatingPoint, Repetition, ScoreValue

EDGE_SRC = Path("docs/edge/stream_bench.c")
MISS_RATES = (0.0, 0.05, 0.10, 0.25, 0.50, 1.0)
DROP_RATES = (0.0, 0.10, 0.25, 0.50)
HOST_CORE_WATTS = 15.0
EDGE_MCU_MILLIWATTS = 15.0
NS_PER_SEC = 1e9


def compile_bench(build_dir: Path) -> Path:
    binary = build_dir / "stream_bench"
    cmd = [
        "gcc",
        "-O3",
        f"-DEPISODE_LIMIT={study_config().contract.windows_per_program}",
        "-std=c99",
        "-Wall",
        "-Wextra",
        "-Werror",
        str(EDGE_SRC),
        "-o",
        str(binary),
        "-lm",
    ]
    subprocess.run(cmd, check=True)  # noqa: S603
    return binary


def parse_bench(output: str) -> dict[str, float | int]:
    found = dict(re.findall(r"([a-z0-9_]+)=([0-9.]+)", output))
    return {
        "wire_bytes": int(found["wire_bytes"]),
        "ram_bytes": int(found["ram_bytes"]),
        "state_bytes": int(found["state_bytes"]),
        "windows": int(found["windows"]),
        "alerts": int(found["alerts"]),
        "mismatches": int(found["mismatches"]),
        "med_ns": float(found["med_ns"]),
        "p95_ns": float(found["p95_ns"]),
        "p99_ns": float(found["p99_ns"]),
        "windows_per_sec": NS_PER_SEC / max(float(found["med_ns"]), 1.0),
        "est_host_nj_per_window": HOST_CORE_WATTS * float(found["med_ns"]),
        "est_mcu_15mw_nj_per_window": EDGE_MCU_MILLIWATTS * float(found["med_ns"]) * 1e-3,
    }


def write_windows(path: Path, windows: np.ndarray) -> None:
    arr = np.ascontiguousarray(windows, dtype=np.float32)
    head = struct.pack("<II", arr.shape[0], arr.shape[1])
    path.write_bytes(head + arr.tobytes())


def reset_flags(lengths: np.ndarray) -> np.ndarray:
    flags = np.zeros(int(lengths.sum()), dtype=np.uint8)
    starts = np.cumsum(lengths) - lengths
    flags[starts] = 1
    return flags


def run_c_bench(
    binary: Path,
    mode: str,
    model_bytes: bytes,
    fixture: tuple[Path, Path, Path],
) -> dict[str, float | int]:
    win_path, rst_path, alert_path = fixture
    model_path = win_path.parent / f"{mode}.bin"
    model_path.write_bytes(model_bytes)
    cycles = str(study_config().compact.cycles)
    proc = subprocess.run(  # noqa: S603
        [str(binary), mode, str(model_path), cycles, str(win_path), str(rst_path), str(alert_path)],
        check=True,
        capture_output=True,
        text=True,
    )
    stats = parse_bench(proc.stdout.strip())
    if stats["mismatches"] != 0:
        raise ValueError(f"C streaming mismatch: {proc.stdout}")
    return stats


def stress_missed_resets(
    scores: np.ndarray, lengths: np.ndarray, threshold: float, benign: np.ndarray
) -> list[dict[str, float]]:
    test_len = int(lengths.sum())
    sc = scores[:test_len]
    starts = np.cumsum(lengths) - lengths
    rows: list[dict[str, float]] = []
    for limit in (0, study_config().contract.windows_per_program):
        rng = np.random.default_rng(4201)
        for rate in MISS_RATES:
            alerts = np.zeros(test_len, dtype=bool)
            total = 0.0
            step = 0
            for ep, (start, length) in enumerate(zip(starts, lengths, strict=True)):
                if ep == 0 or rng.random() >= rate:
                    total = 0.0
                    step = 0
                for off in range(int(length)):
                    if limit and step >= limit:
                        total = 0.0
                        step = 0
                    total += float(sc[start + off])
                    step += 1
                    alerts[start + off] = (total / step) > threshold
            frac = np.add.reduceat(alerts.astype(float), starts) / lengths
            rows.append(
                {
                    "miss_rate": rate,
                    "limit": limit,
                    "coverage": float(frac[~benign].mean()),
                    "fpr": float((frac[benign] > 0).mean()),
                }
            )
    return rows


def stress_dropped_windows(
    scores: np.ndarray, lengths: np.ndarray, threshold: float, benign: np.ndarray
) -> list[dict[str, float]]:
    rng = np.random.default_rng(4301)
    test_len = int(lengths.sum())
    sc = scores[:test_len]
    starts = np.cumsum(lengths) - lengths
    rows: list[dict[str, float]] = []
    for rate in DROP_RATES:
        original, lost = [], 0
        ep_cov: list[float] = []
        ep_fpr: list[float] = []
        for is_ben, start, length in zip(benign, starts, lengths, strict=True):
            block = sc[start : start + int(length)]
            keep = rng.random(len(block)) >= rate
            if not keep.any():
                lost += 1
            obs = block[keep]
            pref = np.cumsum(obs) / np.arange(1, len(obs) + 1)
            al = pref > threshold
            if is_ben:
                ep_fpr.append(float(al.any()))
            else:
                ep_cov.append(float(al.mean()) if len(al) else 0.0)
                original.append(float(al.sum() / length))
        rows.append(
            {
                "drop_rate": rate,
                "empty_episodes": lost,
                "original_coverage": float(np.mean(original)),
                "coverage": float(np.mean(ep_cov)),
                "fpr": float(np.mean(ep_fpr)),
            }
        )
    return rows


def train_models(
    ctx: CompactContext, datas: list, targets: list, setting: tuple[str, str, str, bool]
) -> tuple[list, list, int, int]:
    name, spec, pool, is_bundle = setting
    use = datas if is_bundle or name == "traffic_soft" else datas[:1]
    models, blobs, up_bytes = [], [], 0
    for d in use:
        mod, blob, up = fit_layout(d, targets, spec, pool)
        models.append(mod)
        blobs.append(blob)
        up_bytes += up
    delivery = 0
    if name == "traffic_soft":
        delivery = sum(map(len, blobs)) * len(targets)
        student, blob, up = distill_soft(ctx, datas[0], models)
        models, blobs = [student], [blob]
        up_bytes += up
    return models, blobs, up_bytes, delivery


def main() -> None:
    verify_development_data()
    programs = load_programs()
    splits = reproduce_splits(programs)
    screen = screen_senders(programs, splits)

    bench_rows: list[dict[str, object]] = []
    reset_rows: list[dict[str, object]] = []
    drop_rows: list[dict[str, object]] = []

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        binary = compile_bench(tmp_dir)
        for i, m in enumerate(splits.manifests):
            if not rotation_support(programs, m).supported:
                continue
            ctx = rotation_context(programs, m, frozenset(passed_senders(screen, m.rotation)))
            targets = site_targets(ctx, 1701 + i)
            donor_cost = sum(t.donor_bytes for t in targets)
            datas = [
                layout_data(ctx, Repetition(study_config().compact.first_layout + step))
                for step in range(5)
            ]
            lens = np.r_[ctx.held.lengths, ctx.held.calibration]
            win_path = tmp_dir / "windows.bin"
            rst_path = tmp_dir / "resets.bin"
            write_windows(win_path, ctx.held.windows)
            rst_path.write_bytes(reset_flags(lens).tobytes())

            for setting in (
                ("donor_1_resid_cnt", "donor_resid", "count", False),
                ("donor_5_resid_cnt", "donor_resid", "count", True),
                ("traffic_1_base", "traffic", "equal", False),
                ("traffic_soft", "traffic", "equal", False),
            ):
                name, _, _, is_bundle = setting
                models, blobs, up_bytes, delivery = train_models(ctx, datas, targets, setting)
                raw_sc = np.mean([detector_scores(mod, ctx.held.windows) for mod in models], axis=0)
                pref = prefix_running_mean(raw_sc, lens, ItemCount(0))
                metrics, cuts = measure(ctx.held, pref)
                thr = float(cuts[OperatingPoint.POPULATION_TAIL])
                tail = metrics[OperatingPoint.POPULATION_TAIL]
                if is_bundle:
                    payload = pack(blobs, thr)
                    c_mode = "bundle"
                else:
                    payload = bytes(
                        encode_detector(
                            Detector(models[0].layout, models[0].levels, ScoreValue(thr))
                        )
                    )
                    c_mode = "single"
                al_path = tmp_dir / f"alerts_{name}.bin"
                al_path.write_bytes((pref > thr).astype(np.uint8).tobytes())
                c_stats = run_c_bench(binary, c_mode, payload, (win_path, rst_path, al_path))
                limit = study_config().contract.windows_per_program
                intervals = np.diff(np.append(np.arange(0, len(raw_sc), limit), len(raw_sc)))
                fallback = prefix_running_mean(raw_sc, intervals, ItemCount(0))
                no_reset = tmp_dir / "absent.bin"
                no_reset.write_bytes(bytes(len(raw_sc)))
                al_path.write_bytes((fallback > thr).astype(np.uint8).tobytes())
                guarded = run_c_bench(binary, c_mode, payload, (win_path, no_reset, al_path))
                bench_rows.append(
                    {
                        "recipient": str(m.rotation.recipient),
                        "seed": int(m.rotation.seed),
                        "model": name,
                        "coverage": float(tail[Metric.COVERAGE]),
                        "fpr": float(tail[Metric.FALSE_ALERTS]),
                        "upload_bytes": up_bytes,
                        "detector_sha256": hashlib.sha256(payload).hexdigest(),
                        "teacher_delivery_bytes": delivery,
                        "fallback_mismatches": guarded["mismatches"],
                        "mask_bytes": support_bytes(ctx.sites.panels),
                        "donor_bytes": donor_cost if name.startswith("donor") else 0,
                        **c_stats,
                    }
                )
                reset_rows.extend(
                    {
                        "recipient": str(m.rotation.recipient),
                        "seed": int(m.rotation.seed),
                        "model": name,
                        **row,
                    }
                    for row in stress_missed_resets(raw_sc, ctx.held.lengths, thr, ctx.held.benign)
                )
                drop_rows.extend(
                    {
                        "recipient": str(m.rotation.recipient),
                        "seed": int(m.rotation.seed),
                        "model": name,
                        **row,
                    }
                    for row in stress_dropped_windows(
                        raw_sc, ctx.held.lengths, thr, ctx.held.benign
                    )
                )

    payload = {
        "note": (
            "Measured with compiled C99 stream_bench.c (-O3) on host Linux x86_64 across chunk "
            "sizes {1, 3, 7, 16}. Latency summarizes 101 full ordered passes per fit. "
            "RAM covers decoded model and state, excluding input and benchmark buffers. "
            "Energy figures are analytical proxies from measured wall "
            "latency and nominal power (15 W host core; 15 mW reference MCU at identical "
            "latency), not direct hardware telemetry."
        ),
        "bench": bench_rows,
        "missed_resets": reset_rows,
        "dropped_windows": drop_rows,
    }
    Path("outputs/deployment.json").write_text(
        json.dumps(payload, indent=2, allow_nan=False) + "\n"
    )
    print(f"Wrote outputs/deployment.json ({len(bench_rows)} C-verified models)")


if __name__ == "__main__":
    main()
