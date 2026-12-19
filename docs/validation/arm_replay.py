"""Freestanding Thumb builds and emulated alert parity, with the decoded detector in flash."""

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
from docs.validation.deployment import EDGE_SRC, reset_flags, run_c_bench, write_windows

from fedcueguard.datasets.programs import load_programs, verify_development_data
from fedcueguard.datasets.splits import reproduce_splits
from fedcueguard.experiment.support import held_out
from fedcueguard.learning.residual import prefix_running_mean
from fedcueguard.protocol.detector import Detector, decode_detector, detector_scores
from fedcueguard.types import DetectorBytes, ItemCount

RELEASE_SEED = 41
DIR = Path("outputs/research/arm")
ROM = 0x10000
RAM = 0x20000000
END = RAM + 0x200000
STACK = 4096


def run(tool: str, args: list) -> str:
    binary = shutil.which(tool)
    if not binary:
        raise FileNotFoundError(tool)
    return subprocess.check_output([binary, *args], text=True)  # noqa: S603


def firmware(det: Detector) -> str:
    s = EDGE_SRC.read_text()
    types = s[s.index("#ifndef EPISODE_LIMIT") : s.index("static uint8_t *read_all")]
    core = s[s.index("static inline double score_single") : s.index("static int cmp_double")]
    layout = ",".join(map(str, det.layout.ravel()))
    weights = ",".join(map(str, det.levels.codes.ravel()))
    return f"""#include <stdint.h>
#include <stddef.h>
{types}
{core}
static const uint8_t layout[]={{ {layout} }};
static const int8_t weights[]={{ {weights} }};
static const StreamModel model={{.count=1,.threshold={float(det.threshold).hex()},
.models={{{{.groups={det.layout.shape[1]},.layout=(uint8_t*)layout,.weights=(int8_t*)weights,
.scale={float(det.levels.scale).hex()}f}}}}}};
void replay(float *x, uint8_t *reset, uint8_t *y, unsigned n){{
  StreamState state={{0}};
  for(unsigned i=0;i<n;i++) y[i]=stream_step(&model,&state,x+i*39,reset[i]);
}}
"""


def emulate(cpu: str, flag: str, windows: np.ndarray, flags: np.ndarray) -> dict:
    from unicorn import UC_ARCH_ARM, UC_MODE_MCLASS, UC_MODE_THUMB, Uc  # noqa: PLC0415
    from unicorn.arm_const import (  # noqa: PLC0415
        UC_ARM_REG_LR,
        UC_ARM_REG_R0,
        UC_ARM_REG_R1,
        UC_ARM_REG_R2,
        UC_ARM_REG_R3,
        UC_ARM_REG_SP,
    )

    elf = DIR / "replay.elf"
    binary = DIR / "replay.bin"
    run(
        "arm-none-eabi-gcc",
        [
            "-mcpu=" + cpu,
            "-mthumb",
            "-mfloat-abi=soft",
            "-ffreestanding",
            "-nostdlib",
            flag,
            "-Wl,-Ttext=0x10000,-e,replay",
            "-o",
            elf,
            DIR / "replay.c",
            "-lgcc",
        ],
    )
    run("arm-none-eabi-objcopy", ["-O", "binary", elf, binary])
    entry = next(
        int(s.split()[0], 16)
        for s in run("arm-none-eabi-nm", [elf]).splitlines()
        if s.endswith(" T replay")
    )
    code = binary.read_bytes()
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    uc.mem_map(ROM, 0x10000)
    uc.mem_write(ROM, code)
    uc.mem_map(RAM, END - RAM)
    uc.mem_write(END - STACK, b"\xa5" * STACK)
    x = windows.tobytes()
    rst = RAM + len(x)
    dest = rst + len(flags)
    if dest + len(flags) > END - STACK:
        raise ValueError("Fixture too large")
    uc.mem_write(RAM, x)
    uc.mem_write(rst, flags.tobytes())
    uc.mem_write(dest, b"\xff" * len(flags))
    for reg, val in [
        (UC_ARM_REG_R0, RAM),
        (UC_ARM_REG_R1, rst),
        (UC_ARM_REG_R2, dest),
        (UC_ARM_REG_R3, len(flags)),
        (UC_ARM_REG_SP, END),
        (UC_ARM_REG_LR, ROM + 0xFFFF),
    ]:
        uc.reg_write(reg, val)
    uc.emu_start(entry | 1, ROM + 0xFFFE, timeout=60_000_000)
    stack = uc.mem_read(END - STACK, STACK)
    return {
        "cpu": cpu,
        "flag": flag,
        "image_bytes": len(code),
        "stack_touched": len(stack.lstrip(b"\xa5")),
        "alerts": bytes(uc.mem_read(dest, len(flags))),
    }


def main() -> None:
    DIR.mkdir(parents=True, exist_ok=True)
    verify_development_data()
    programs = load_programs()
    m = next(
        v
        for v in reproduce_splits(programs).manifests
        if v.rotation.seed == RELEASE_SEED and str(v.rotation.recipient) == "mips"
    )
    held = held_out(programs, m)
    payload = Path("outputs/releases/seed41_mips_residual/detector.bin").read_bytes()
    det = decode_detector(DetectorBytes(payload))
    (DIR / "replay.c").write_text(firmware(det))
    windows = np.ascontiguousarray(held.windows, dtype=np.float32)
    lengths = np.r_[held.lengths, held.calibration]
    flags = reset_flags(lengths)
    raw = detector_scores(det, windows)
    y = (prefix_running_mean(raw, lengths, ItemCount(0)) > det.threshold).astype(np.uint8)
    files = DIR / "windows.bin", DIR / "reset.bin", DIR / "alerts.bin"
    write_windows(files[0], windows)
    files[1].write_bytes(flags.tobytes())
    files[2].write_bytes(y.tobytes())
    host = []
    arm = []
    for opt in ("-Os", "-O2", "-O3"):
        binary = DIR / "host"
        run("gcc", [opt, "-std=c99", EDGE_SRC, "-o", binary])
        stats = run_c_bench(binary, "single", payload, files)
        host.append(
            {
                "flag": opt,
                **{k: stats[k] for k in ("med_ns", "p95_ns", "p99_ns", "mismatches", "windows")},
            }
        )
        for cpu in ("cortex-m0", "cortex-m4"):
            r = emulate(cpu, opt, windows, flags)
            if r.pop("alerts") != y.tobytes():
                raise ValueError((cpu, opt, "alert mismatch"))
            arm.append({**r, "mismatches": 0, "windows": len(y), "alerts": int(y.sum())})
    record = {
        "arm": arm,
        "host": host,
        "gcc": run("gcc", ["-dumpfullversion"]).strip(),
        "cross": run("arm-none-eabi-gcc", ["-dumpfullversion"]).strip(),
    }
    Path("outputs/arm_replay.json").write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    main()
