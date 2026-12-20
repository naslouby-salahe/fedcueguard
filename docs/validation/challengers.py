"""Matched source-only competitors. Float32 logical tensor costs, no protocol headers."""

from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
from docs.validation.residual_host import site_targets

from fedcueguard.datasets.programs import load_programs, verify_development_data
from fedcueguard.datasets.splits import reproduce_splits
from fedcueguard.experiment.compact import rotation_context
from fedcueguard.experiment.screen import screen_senders
from fedcueguard.experiment.support import measure, passed_senders, rotation_support
from fedcueguard.learning.residual import prefix_running_mean
from fedcueguard.types import ItemCount, Metric, OperatingPoint

if TYPE_CHECKING:
    from torch import Tensor, nn

    from fedcueguard.experiment.compact import CompactContext

ROUNDS = (1, 5, 10, 25, 50)
BATCH = 512


def network(dim: int, scale: int = 1) -> nn.Sequential:
    from torch import nn

    return nn.Sequential(
        nn.Linear(dim, 64 * scale),
        nn.ReLU(),
        nn.Linear(64 * scale, 32 * scale),
        nn.ReLU(),
        nn.Linear(32 * scale, 16 * scale),
        nn.ReLU(),
        nn.Linear(16 * scale, 2),
    )


def evaluate(ctx: CompactContext, scores: np.ndarray, meta: dict) -> dict:
    lens = np.r_[ctx.held.lengths, ctx.held.calibration]
    metrics, cuts = measure(ctx.held, prefix_running_mean(scores.astype(float), lens, ItemCount(0)))
    point = OperatingPoint.POPULATION_TAIL
    return {
        **meta,
        "coverage": float(metrics[point][Metric.COVERAGE]),
        "fpr": float(metrics[point][Metric.FALSE_ALERTS]),
        "threshold": float(cuts[point]),
        "matched": float(metrics[OperatingPoint.RANKING][Metric.MATCHED_COVERAGE]),
    }


def tensor(a: np.ndarray) -> Tensor:
    import torch

    return torch.tensor(a, dtype=torch.float32)


def costs(method: str, r: int, size: int, wire: int) -> dict:
    return {"method": method, "round": r, "release": size + 8, "communication": wire}


def mentor_loss(pair: tuple, data: tuple, weights: Tensor, r: int) -> Tensor:
    import torch.nn.functional as f

    student, (teacher, align) = pair
    x, y = data
    s = student[:4](x)
    t = teacher[:4](x)
    a, b = student[4:](s), teacher[4:](t)
    temp = 3 * 0.95 ** (r / 10)
    kd = (
        sum(
            f.kl_div(
                (u / temp).log_softmax(1), (v.detach() / temp).softmax(1), reduction="batchmean"
            )
            for u, v in ((a, b), (b, a))
        )
        * temp**2
    )
    z = align(t)
    match = f.mse_loss(z, s) + 0.5 * (1 - f.cosine_similarity(z, s).mean())
    return (
        f.cross_entropy(a, y, weight=weights)
        + f.cross_entropy(b, y, weight=weights)
        + 0.2 * kd
        + 0.08 * match
    )


def local(shared: nn.Sequential, data: tuple, mentor: tuple | None, settings: tuple) -> Tensor:
    import torch
    import torch.nn.functional as f

    mu, r = settings
    x, y = data
    student = deepcopy(shared)
    params = list(student.parameters())
    if mentor:
        params.extend(p for module in mentor for p in module.parameters())
    opt = torch.optim.AdamW(params, lr=0.003, weight_decay=0.001)
    weights = (1 - 0.999 ** y.bincount(minlength=2).float()).clamp_min(0.001).reciprocal()
    for idx in torch.randperm(len(y)).split(BATCH):
        opt.zero_grad()
        if mentor:
            loss = mentor_loss((student, mentor), (x[idx], y[idx]), weights, r)
        else:
            loss = f.cross_entropy(student(x[idx]), y[idx], weight=weights)
        if mu:
            loss = loss + mu / 2 * sum(
                (p - q.detach()).square().sum()
                for p, q in zip(student.parameters(), shared.parameters(), strict=True)
            )
        loss.backward()
        opt.step()
    return torch.nn.utils.parameters_to_vector(student.parameters()).detach()


def federate(data: list, test: Tensor, name: str, seed: int) -> list:
    import torch
    from torch.nn.utils import parameters_to_vector, vector_to_parameters

    torch.manual_seed(seed)
    dim = test.shape[1]
    shared = network(dim)
    if name.startswith("tiny"):
        width = int(name.removeprefix("tiny"))
        shared = torch.nn.Sequential(
            torch.nn.Linear(dim, width), torch.nn.ReLU(), torch.nn.Linear(width, 2)
        )
    mentors = [
        (network(dim, 2), torch.nn.Linear(64, 32)) if name == "sentinel_port" else None
        for _ in data
    ]
    mu = {"prox": 0.1, "prox1": 1.0}.get(name, 0.0)
    rows = []
    weights = tensor(np.array([len(y) for _, y in data]))
    for r in range(1, max(ROUNDS) + 1):
        old = parameters_to_vector(shared.parameters()).detach()
        new = torch.stack(
            [
                local(shared, pair, mentor, (mu, r))
                for pair, mentor in zip(data, mentors, strict=True)
            ]
        )
        if mentors[0]:
            delta = new - old
            norm = delta.norm(dim=1, keepdim=True).clamp_min(1e-8)
            avg = old + norm.mean() * (delta / norm).mean(0)
        else:
            avg = weights @ new / weights.sum()
        vector_to_parameters(avg, shared.parameters())
        if r in ROUNDS:
            size = 4 * avg.numel()
            rows.append(
                (
                    shared(test).softmax(1)[:, 1].detach().numpy(),
                    costs(name, r, size, 2 * r * size * len(data)),
                )
            )
    return rows


def consensus(data: list, test: Tensor, seed: int) -> list:
    import torch
    import torch.nn.functional as f

    torch.manual_seed(seed)
    models = [network(test.shape[1], i + 1) for i in range(len(data))]
    opts = [torch.optim.AdamW(net.parameters(), lr=0.003) for net in models]
    public = torch.cat([x[:64] for x, _ in data])
    size = sum(p.numel() * 4 for net in models for p in net.parameters())
    rows = []
    for r in range(max(ROUNDS) + 1):
        target = torch.stack([net(public).detach() for net in models]).mean(0)
        for model, opt, (x, y) in zip(models, opts, data, strict=True):
            if r:
                opt.zero_grad()
                f.mse_loss(model(public), target).backward()
                opt.step()
            for idx in (torch.randperm(len(y) - 64) + 64).split(BATCH):
                opt.zero_grad()
                f.cross_entropy(model(x[idx]), y[idx]).backward()
                opt.step()
        if r in ROUNDS:
            score = torch.stack([net(test).softmax(1)[:, 1].detach() for net in models]).mean(0)
            wire = size + public.numel() * 4 * len(data) + 2 * r * len(data) * target.numel() * 4
            rows.append((score.numpy(), costs("fedmd_port", r, size, wire)))
    return rows


def forest(data: list, test: Tensor, seed: int) -> list:
    from sklearn.ensemble import RandomForestClassifier

    rows = []
    for depth in (4, 12):
        models = [
            RandomForestClassifier(
                n_estimators=32, max_depth=depth, class_weight="balanced", random_state=seed + i
            ).fit(x, y)
            for i, (x, y) in enumerate(data)
        ]
        size = sum(
            tree.tree_.__getstate__()[key].nbytes
            for model in models
            for tree in model.estimators_
            for key in ("nodes", "values")
        )
        score = np.mean([model.predict_proba(test)[:, 1] for model in models], axis=0)
        rows.append((score, costs(f"forest{depth}", 1, size, size)))
    return rows


def features(x: np.ndarray) -> Tensor:
    return tensor(np.sign(x) * np.log1p(np.abs(x)))


def trial(ctx: CompactContext, targets: list, truth: list, seed: int) -> list:
    import torch

    rows = []
    test = features(ctx.held.windows)
    for label, ys in (("true", truth), ("proxy", [t.groups["donor"] for t in targets])):
        data = [
            (features(p.windows), torch.tensor(np.repeat(y, p.lengths), dtype=torch.long))
            for p, y in zip(ctx.sites.panels, ys, strict=True)
        ]
        checks = forest(data, test, seed)
        checks.extend(consensus(data, test, seed))
        for name in ("avg", "prox", "prox1", "sentinel_port"):
            checks.extend(federate(data, test, name, seed))
        for score, meta in checks:
            rows.append(
                evaluate(
                    ctx,
                    score,
                    {
                        **meta,
                        "supervision": label,
                        "extra_donor": sum(t.donor_bytes for t in targets)
                        if label == "proxy"
                        else 0,
                    },
                )
            )
    return rows


def rotation(job: tuple) -> list:
    ctx = job[0]
    rows = trial(*job)
    print("rotation", job[-1], flush=True)
    return [
        {"seed": int(ctx.rotation.seed), "recipient": str(ctx.rotation.recipient), **r}
        for r in rows
    ]


def main() -> None:
    import torch

    torch.set_num_threads(1)
    verify_development_data()
    programs = load_programs()
    splits = reproduce_splits(programs)
    screen = screen_senders(programs, splits)
    jobs = []
    for i, m in enumerate(splits.manifests):
        if rotation_support(programs, m).supported:
            ctx = rotation_context(programs, m, frozenset(passed_senders(screen, m.rotation)))
            truth = [
                np.array([h not in programs.benign for h in m.roles[v.lab]])
                for v in ctx.sites.views
            ]
            jobs.append((ctx, site_targets(ctx, 1701 + i), truth, 1701 + i))
    with ProcessPoolExecutor(3) as pool:
        rows = [r for group in pool.map(rotation, jobs) for r in group]
    Path("outputs/challengers.json").write_text(json.dumps(rows, allow_nan=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
