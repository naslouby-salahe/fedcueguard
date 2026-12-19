"""Separate the effect of pooling, confidence, proxy quality and source labels."""

import json
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path

import numpy as np
from docs.validation.residual_host import score_record, site_targets

from fedcueguard.config import study_config
from fedcueguard.datasets.programs import Programs, load_programs, verify_development_data
from fedcueguard.datasets.splits import SplitManifest, build_components, reproduce_splits
from fedcueguard.experiment.adaptive.prefix_training import histogram_model, source_probability
from fedcueguard.experiment.compact import CompactContext, layout_data, rotation_context
from fedcueguard.experiment.screen import screen_senders
from fedcueguard.experiment.support import passed_senders, rotation_support
from fedcueguard.learning.adaptive_ferns import EpisodeMasses
from fedcueguard.learning.residual import prefix_running_mean, residual_masses
from fedcueguard.protocol.detector import detector_scores, encode_detector
from fedcueguard.types import ItemCount, Repetition, SplitRole, Switch


def arms(
    proxy: tuple, labels: tuple, rng: np.random.Generator
) -> Iterator[tuple[str, EpisodeMasses]]:
    g, p = proxy
    y, py = labels
    floor = study_config().residual.floor
    err = np.abs(g - p)
    plain = EpisodeMasses(g, 1 - g)
    residual = residual_masses(g, p)
    for alpha in (0.5, 1.0):
        soft = (1 - alpha) * g + alpha * p
        yield f"soft_{alpha}", EpisodeMasses(soft, 1 - soft)
    yield "equal", plain
    yield "count", plain
    yield "residual_equal", residual
    yield "residual", residual
    yield "source_labels", EpisodeMasses(y, 1 - y)
    yield "source_labels_residual", residual_masses(y, py)
    for name, w in [
        ("linear", floor + err),
        ("quartic", floor + err**4),
        ("easy", floor + (1 - err) ** 2),
        ("entropy_proxy", floor + 4 * p * (1 - p)),
        ("focal_factor", err**2),
    ]:
        yield name, EpisodeMasses(g * w, (1 - g) * w)
    for i in range(10):
        shuffled = p.copy()
        for val in np.unique(g):
            shuffled[g == val] = rng.permutation(p[g == val])
        yield f"permuted_{i}", residual_masses(g, shuffled)


def intervals(tests: list) -> list:
    reps = 5000
    keys = list(tests[0][2])
    all_ids = np.unique(np.concatenate([t[0] for t in tests]))
    rng = np.random.default_rng(7181)
    # One multiplier per similarity component shared across arms, seeds and layouts.
    weights = rng.exponential(size=(reps, len(all_ids)))
    out = []
    for is_benign in (False, True):
        point = []
        boot = np.zeros((reps, len(keys)))
        for owners, benign, arms_by_name, _ in tests:
            select = benign == is_benign
            x = np.column_stack([arms_by_name["residual"] - arms_by_name[k] for k in keys])[select]
            w = weights[:, np.searchsorted(all_ids, owners[select])]
            boot += (w @ x) / w.sum(1, keepdims=True)
            point.append(x.mean(0))
        point = np.array(point) * 100
        subset = [t[3] for t in tests]
        for i, name in enumerate(keys):
            by_arch = {
                a: float(point[np.array(subset) == a, i].mean()) for a in sorted(set(subset))
            }
            out.append(
                {
                    "comparator": name,
                    "metric": "fpr" if is_benign else "coverage",
                    "delta_pp": float(point[:, i].mean()),
                    "interval": np.percentile(100 * boot[:, i] / len(tests), [2.5, 97.5]).tolist(),
                    "by_arch": by_arch,
                    "components": len(all_ids),
                    "replicates": reps,
                }
            )
    return out


def source_arms(ctx: CompactContext, programs: Programs, m: SplitManifest, i: int) -> tuple:
    targets = site_targets(ctx, 1701 + i)
    by_arm = defaultdict(list)
    for j, (site, panel, t) in enumerate(
        zip(ctx.sites.views, ctx.sites.panels, targets, strict=True)
    ):
        y = np.array([h not in programs.benign for h in m.roles[site.lab]], dtype=float)
        from sklearn.linear_model import LogisticRegression
        from sklearn.model_selection import StratifiedKFold, cross_val_predict
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler

        teacher = make_pipeline(
            StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=1000)
        )
        folds = StratifiedKFold(4, shuffle=True, random_state=int(m.rotation.seed) + j)
        hp = cross_val_predict(teacher, site.hosts, y, cv=folds, method="predict_proba")[:, 1]
        by_arm["privileged_logistic"].append(EpisodeMasses(hp, 1 - hp))
        mix = 0.5 * (hp + y)
        by_arm["privileged_blend"].append(EpisodeMasses(mix, 1 - mix))
        py = source_probability(panel, y, m.rotation.seed, ItemCount(j))
        for key in ("traffic", "oracle_size"):
            g = t.groups[key]
            by_arm[key + "_residual"].append(residual_masses(g, t.probs[key]))
            if key == "traffic":
                by_arm["traffic"].append(EpisodeMasses(g, 1 - g))
        for name, mass in arms(
            (t.groups["donor"], t.probs["donor"]), (y, py), np.random.default_rng([7331, i, j])
        ):
            by_arm.setdefault(name, []).append(mass)
    return targets, by_arm


def main() -> None:
    verify_development_data()
    programs = load_programs()
    splits = reproduce_splits(programs)
    screen = screen_senders(programs, splits)
    ref = {
        (r["seed"], r["recipient"], r["block"]): r
        for r in json.loads(Path("results/followup/residual_host.json").read_text())["rows"]
        if r["method"] == "donor_resid_cnt" and r["mode"] == "single1"
    }
    rows = []
    owner = {programs.hashes[j]: i for i, g in enumerate(build_components(programs)) for j in g}
    tests = []
    for i, m in enumerate(splits.manifests):
        if not rotation_support(programs, m).supported:
            continue
        ctx = rotation_context(programs, m, frozenset(passed_senders(screen, m.rotation)))
        targets, by_arm = source_arms(ctx, programs, m, i)
        owners = np.array([owner[h] for h in m.roles[SplitRole.TEST]])
        lengths = ctx.held.lengths
        starts = np.cumsum(lengths) - lengths
        for block in (1, 2):
            data = layout_data(
                ctx, Repetition(study_config().compact.first_layout + 5 * (block - 1))
            )
            values = {}
            for name, masses in by_arm.items():
                fit = histogram_model(
                    data, masses, Switch(name not in {"equal", "residual_equal", "traffic"})
                )
                key = int(m.rotation.seed), str(m.rotation.recipient), f"block{block}"
                meta = {
                    "seed": key[0],
                    "recipient": key[1],
                    "block": key[2],
                    "method": name,
                    "upload_bytes": fit.upload,
                    "donor_bytes": 0
                    if name.startswith(("source_labels", "traffic", "privileged"))
                    else sum(t.donor_bytes for t in targets),
                }
                r = score_record(
                    ctx,
                    detector_scores(fit.detector, ctx.held.windows),
                    meta,
                    [bytes(encode_detector(fit.detector))],
                )
                if name == "residual":
                    for field in ("detector_sha256", "coverage", "fpr", "threshold"):
                        if r[field] != ref[key][field]:
                            raise ValueError((key, field))
                rows.append(r)
                scores = detector_scores(fit.detector, ctx.held.windows[: lengths.sum()])
                raw = prefix_running_mean(scores, lengths, ItemCount(0))
                hits = np.add.reduceat(raw > r["threshold"], starts)
                val = np.where(ctx.held.benign, hits > 0, hits / lengths)
                if not np.allclose(
                    [val[~ctx.held.benign].mean(), val[ctx.held.benign].mean()],
                    [r["coverage"], r["fpr"]],
                    atol=1e-12,
                    rtol=0,
                ):
                    raise ValueError((name, "program parity"))
                values[name] = val
            tests.append((owners, ctx.held.benign, values, str(m.rotation.recipient)))
    Path("outputs/uncertainty.json").write_text(
        json.dumps(intervals(tests), indent=2, allow_nan=False) + "\n"
    )
    Path("outputs/mechanism.json").write_text(json.dumps(rows, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
