"""Causal alert recovery on fixed scores, preserving the original onset definition."""

import hashlib
import json
from collections.abc import Iterator
from pathlib import Path

import numpy as np
from docs.validation.continuous import MIXED_PREFIX, ROOT, stream

from fedcueguard.learning.calibration import calibration_threshold
from fedcueguard.types import OperatingPoint

OUT = Path("outputs")


def starts(flags: np.ndarray) -> np.ndarray:
    return flags & ~np.roll(flags, 1, axis=-1) | (flags & (np.arange(flags.shape[-1]) == 0))


def rolling(raw: np.ndarray, span: int) -> np.ndarray:
    z = np.cumsum(np.clip(raw, -2, 4).astype(float), axis=-1)
    z[..., span:] -= z[..., :-span].copy()
    z[..., : span - 1] = -np.inf
    return z / span


def cutoffs(c: np.ndarray) -> dict:
    out = {}
    for span in (4, 8, 12, 16):
        scores = rolling(c[: len(c) // 64 * 64], span).reshape(-1, 64).max(1)
        out[span] = float(calibration_threshold(scores, OperatingPoint.POPULATION_TAIL)) + 0.07
    return out


def policies(raw: np.ndarray, high: np.ndarray, cuts: dict) -> Iterator[tuple[str, np.ndarray]]:
    yield "restart", high
    yield "positive_gate", high & (raw > 0)
    idx = np.arange(raw.shape[-1])
    entry = starts(high)
    last_entry = np.maximum.accumulate(np.where(entry, idx, -1), axis=-1)
    for span in (1, 2, 3, 4, 8):
        # Close only after a full negative streak since entry. Never reopen a stale alarm.
        last_positive = np.maximum.accumulate(np.where(raw > 0, idx, -1), axis=-1)
        close = idx - np.maximum(last_positive, last_entry) >= span
        closed = np.maximum.accumulate(np.where(close, idx, -1), axis=-1)
        yield f"clear_{span}", high & (last_entry > closed)
    for span, cut in cuts.items():
        fast = rolling(raw, span) > cut
        yield f"rolling_{span}", fast
        yield f"either_{span}", fast | high
    for span in (2, 4, 8):
        total = np.cumsum(np.clip(raw, -2, 4).astype(float), axis=-1)
        recent = total.copy()
        recent[..., span:] -= total[..., :-span]
        yield f"mean_{span}", high & (entry | (recent > 0))


def measure(raw: np.ndarray, high: np.ndarray, width: int, cuts: dict) -> Iterator[dict]:
    a = MIXED_PREFIX
    b = a + width
    base = starts(high)[:, a:b].any(1)
    for name, flags in policies(raw, high, cuts):
        on = starts(flags)
        hits = on[:, a:b].any(1)
        suffix = flags[:, b:]
        yield {
            "policy": name,
            "trials": len(raw),
            "hits": int(hits.sum()),
            "lost": int((base & ~hits).sum()),
            "gained": int((hits & ~base).sum()),
            "prefix_alerts": int(flags[:, :a].any(1).sum()),
            "attack_alert_flows": int(flags[:, a:b].sum()),
            "suffix_alert_trials": int(suffix.any(1).sum()),
            "suffix_alert_flows": int(suffix.sum()),
            "suffix_starts": int(on[:, b:].sum()),
            "carry_lengths": np.cumprod(suffix, axis=1).sum(1).tolist(),
        }


def study(scores: tuple, refs: list[dict], site: str) -> Iterator[dict]:
    p, n, c = scores
    cuts = cutoffs(c)
    cut = refs[0]["threshold"]
    bg = stream(n) > cut
    backgrounds = {k: (int(starts(v).sum()), int(v.sum())) for k, v in policies(n, bg, cuts)}
    for ref in refs:
        width = ref["width"]
        count = ref["trials"]
        for offset in (0, 1):
            # Additional disjoint slices where available. No refitting.
            if (offset + 1) * count * width > len(p) or (offset + 1) * count * 512 > len(n):
                continue
            i = offset * count
            neg = n[i * 512 : (i + count) * 512].reshape(count, 512)
            pos = p[i * width : (i + count) * width].reshape(count, width)
            x = np.column_stack((neg[:, :256], pos, neg[:, 256:]))
            high = np.array([stream(v) > cut for v in x])
            for row in measure(x, high, width, cuts):
                name = row["policy"]
                found = (row["hits"], row["suffix_alert_trials"], backgrounds[name][0])
                expected = (ref["new_onsets"], ref["suffix_alerts"], ref["background_starts"])
                if name == "restart" and not offset and found != expected:
                    raise ValueError("Restart baseline mismatch")
                if name.startswith("clear_") and (
                    row["lost"]
                    or row["gained"]
                    or backgrounds[name][0] != backgrounds["restart"][0]
                    or not np.array_equal(starts(high), starts(dict(policies(x, high, {}))[name]))
                ):
                    raise ValueError("Onset mismatch")
                yield {
                    "site": site,
                    "width": width,
                    "offset": offset,
                    "hours": ref["background_hours"],
                    "background_starts": backgrounds[name][0],
                    "background_alert_flows": backgrounds[name][1],
                    "background_flows": len(n),
                    **row,
                }


def main() -> None:
    path = ROOT / "diad_hgb_scores.npz"
    diad = json.loads((OUT / "continuous.json").read_text())
    if hashlib.sha256(path.read_bytes()).hexdigest() != diad["scores_sha256"]:
        raise ValueError("Score digest mismatch")
    iomt = json.loads((OUT / "confirmation.json").read_text())["ciciomt_2024_arp"]["continuous"]
    rows = []
    for file, source in [(path, diad["rows"]), (OUT / "iomt_scores.npz", iomt)]:
        groups = {}
        for r in source:
            if r["policy"] == "restart_aware":
                key = r["mode"]
                if "arp_file" in r:
                    key += f"_{r['arp_file']}_{r['benign_file']}"
                groups.setdefault(key, []).append(r)
        with np.load(file) as arr:
            for key, refs in groups.items():
                rows.extend(study(tuple(arr[key + "_" + k] for k in "pnc"), refs, key))
    (OUT / "recovery.json").write_text(json.dumps(rows, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
