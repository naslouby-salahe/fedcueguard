"""Size-matched host and traffic controls using actual compact upload and detector codecs."""

import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
from docs.validation.bundle import pack, replay
from docs.validation.signatures import running

from fedcueguard.config import study_config
from fedcueguard.core.partition import above_mean_groups, above_median_groups, traffic_groups
from fedcueguard.datasets.programs import load_programs, verify_development_data
from fedcueguard.datasets.splits import reproduce_splits
from fedcueguard.experiment.compact import (
    CompactContext,
    _proxies,
    _verified,
    donor_variant,
    fit_proxies,
    layout_data,
    rotation_context,
)
from fedcueguard.experiment.screen import screen_senders
from fedcueguard.experiment.support import measure, passed_senders, rotation_support
from fedcueguard.protocol.detector import encode_detector
from fedcueguard.types import ByteCount, Metric, OperatingPoint, Repetition


def match(z: np.ndarray, n: int) -> np.ndarray:
    order = np.argsort(-z, kind="stable")
    out = np.zeros(len(z))
    out[order[:n]] = 1
    return out


def groups(ctx: CompactContext, seed: int) -> dict:
    from scipy.stats import rankdata

    rng = np.random.default_rng(seed)
    teachers = _proxies(ctx, donor_variant())
    out = {}
    for site, teacher in zip(ctx.sites.views, teachers, strict=True):
        traffic = traffic_groups(site.cue)
        n = int(traffic.sum())
        t = rankdata(site.cue) / len(traffic)
        h = rankdata(site.hosts.astype(float) @ site.moment) / len(t)
        placebo = rng.permutation(h)
        options = {
            "traffic": traffic,
            "mean": above_mean_groups(site.cue),
            "median": above_median_groups(site.cue),
            "oracle_size": match(t, int(teacher.groups.sum())),
            "local_teacher_size": match(h + 0.01 * t, int(teacher.groups.sum())),
            "shuffled_teacher_size": match(placebo + 0.01 * t, int(teacher.groups.sum())),
            "donor": teacher.groups,
            "donor_matched": match(teacher.groups + 0.01 * t, n),
            "local": match(h + 0.01 * t, n),
        }
        for a in (0.25, 0.5, 1.0, 2.0):
            for key, u in (("host", h), ("placebo", placebo), ("guard", teacher.groups)):
                options[f"{key}_{a}"] = match(t + a * u, n)
        for q in (0.1, 0.2, 0.3, 0.4):
            count = round(q * len(t))
            options[f"traffic_top_{q}"] = match(t, count)
            options[f"local_top_{q}"] = match(h + 0.01 * t, count)
        for key, g in options.items():
            donor = key.startswith(("donor", "guard")) or "size" in key
            out.setdefault(key, []).append(
                replace(teacher, groups=g, payload=teacher.payload if donor else ByteCount(0))
            )
    return out


def study(offset: int) -> list[dict]:
    verify_development_data()
    p = load_programs()
    s = reproduce_splits(p)
    screen = screen_senders(p, s)
    rows = []
    for i, m in enumerate(s.manifests):
        if not rotation_support(p, m).supported:
            continue
        ctx = rotation_context(p, m, frozenset(passed_senders(screen, m.rotation)))
        targets = groups(ctx, 771 + i)
        pool = {name: [] for name in targets}
        blobs = {name: [] for name in targets}
        for step in range(5):
            data = layout_data(ctx, Repetition(study_config().compact.first_layout + step + offset))
            for name, proxies in targets.items():
                f = fit_proxies(ctx, data, tuple(proxies), donor_variant().accounting)
                _verified(f.detector, ctx.held, f.scores)
                pool[name].append(f.scores)
                blobs[name].append(encode_detector(f.detector))
                t = f.fit.metrics[OperatingPoint.POPULATION_TAIL]
                rows.append(
                    {
                        "recipient": m.rotation.recipient,
                        "seed": m.rotation.seed,
                        "repeat": step,
                        "matched": f.fit.metrics[OperatingPoint.RANKING][Metric.MATCHED_COVERAGE],
                        "target": name,
                        "coverage": t[Metric.COVERAGE],
                        "fpr": t[Metric.FALSE_ALERTS],
                        "bytes": f.fit.detector_bytes,
                        "upload": f.fit.upload_bytes,
                        "donor": f.fit.donor_bytes,
                    }
                )
        lens = np.r_[ctx.held.lengths, ctx.held.calibration]
        for name, parts in pool.items():
            score = np.mean(parts, axis=0)
            for mode, v in (
                ("average", score),
                ("prefix", running(score, lens, 0)),
                ("slow", running(score, lens, 2)),
            ):
                metrics, cuts = measure(ctx.held, v)
                t = metrics[OperatingPoint.POPULATION_TAIL]
                extra = {}
                if mode == "prefix":
                    threshold = cuts[OperatingPoint.POPULATION_TAIL]
                    blob = pack(blobs[name], threshold)
                    if not np.array_equal(replay(blob, ctx.held.windows, lens), v > threshold):
                        raise ValueError("Bundle alert mismatch")
                    extra = {"bundle_bytes": len(blob), "alerts_checked": len(v)}
                rows.append(
                    {
                        "recipient": m.rotation.recipient,
                        "seed": m.rotation.seed,
                        "repeat": mode,
                        "matched": metrics[OperatingPoint.RANKING][Metric.MATCHED_COVERAGE],
                        **extra,
                        "target": name,
                        "coverage": t[Metric.COVERAGE],
                        "fpr": t[Metric.FALSE_ALERTS],
                    }
                )
        print(i, flush=True)
    return rows


if __name__ == "__main__":
    extra = "--extra" in sys.argv
    Path("outputs/swaps_extra.json" if extra else "outputs/swaps.json").write_text(
        json.dumps(study(5 if extra else 0), indent=2, allow_nan=False) + "\n"
    )
