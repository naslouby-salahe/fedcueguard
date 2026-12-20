"""Fixed four-way comparison on matched source proxies and held-out populations."""

from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
from docs.validation.challengers import features, mentor_loss, network
from docs.validation.family_transfer import select
from docs.validation.reliable import corrupt

from fedcueguard.datasets.programs import load_programs, verify_development_data
from fedcueguard.datasets.splits import SplitReport, build_components, reproduce_splits
from fedcueguard.experiment.compact import CompactContext, _proxies, donor_variant, rotation_context
from fedcueguard.experiment.screen import _screen_all
from fedcueguard.experiment.support import passed_senders, rotation_support
from fedcueguard.learning.calibration import calibration_threshold, run_maxima
from fedcueguard.learning.residual import prefix_running_mean
from fedcueguard.types import ItemCount, OperatingPoint

if TYPE_CHECKING:
    from torch import Tensor

CHECKS = (10, 50)
CLIENTS = 3
BATCH = 512
MINIBATCH = "--minibatch" in sys.argv
DEVICE = "cpu" if MINIBATCH else "cuda"


def measure(ctx: CompactContext, scores: Tensor) -> dict:
    held = ctx.held
    lens = np.r_[held.lengths, held.calibration]
    pref = prefix_running_mean(scores.detach().cpu().numpy().astype(float), lens, ItemCount(0))
    maxima = run_maxima(pref, lens)
    cut = calibration_threshold(maxima[len(held.lengths) :], OperatingPoint.POPULATION_TAIL)
    if cut is None:
        raise ValueError("Unsupported calibration")
    hits = np.add.reduceat(pref > cut, np.cumsum(lens) - lens)[: len(held.lengths)]
    return {
        "cut": float(cut),
        "coverage": float((hits / held.lengths)[~held.benign].mean()),
        "fpr": float((hits[held.benign] > 0).mean()),
    }


def source_data(ctx: CompactContext, proxies: tuple, setup: tuple) -> list:
    import torch

    index, mode = setup
    data = []
    for j, (site, panel, proxy) in enumerate(
        zip(ctx.sites.views, ctx.sites.panels, proxies, strict=True)
    ):
        rng = np.random.default_rng([8001, 0, index, j])
        g = corrupt(proxy.groups, site.cue, mode, rng)
        x = features(panel.windows).to(DEVICE)
        y = torch.tensor(np.repeat(g, panel.lengths), device=DEVICE, dtype=torch.long)
        picked = np.random.default_rng([371, index, j]).permutation(len(g))[:4]
        mask = np.repeat(np.isin(np.arange(len(g)), picked), panel.lengths)
        data.append((x, y, torch.tensor(mask, device=DEVICE)))
    return data


def clients(models: list, data: list, method: str) -> list:
    import torch

    md = method == "fedmd"
    local = []
    for model, (features_in, labels, mask) in zip(models, data, strict=True):
        x, y = (features_in[~mask], labels[~mask]) if md else (features_in, labels)
        w = y.bincount(minlength=2).float().clamp_min(1).reciprocal()
        mentor = None
        params = list(model.parameters())
        if method == "sentinel":
            mentor = (network(x.shape[1], 2).to(DEVICE), torch.nn.Linear(64, 32).to(DEVICE))
            params.extend(p for net in mentor for p in net.parameters())
        opt = torch.optim.AdamW(params, lr=0.003, weight_decay=0.001, fused=not MINIBATCH)
        local.append((x, y, w, mentor, opt))
    return local


def update(net: object, client: tuple, settings: tuple, alignment: tuple) -> None:
    import torch
    import torch.nn.functional as f
    from torch.nn.utils import parameters_to_vector, vector_to_parameters

    x, y, w, mentor, opt = client
    method, r, shared = settings
    public, target = alignment
    md = method == "fedmd"
    if not md:
        vector_to_parameters(shared.clone(), net.parameters())
        opt.state.clear()
    elif r:
        opt.zero_grad()
        f.mse_loss(net(public), target).backward()
        opt.step()
    steps = torch.randperm(len(y)).split(BATCH) if MINIBATCH else (slice(None),) * 3
    for idx in steps:
        opt.zero_grad()
        loss = (
            mentor_loss((net, mentor), (x[idx], y[idx]), w, r)
            if mentor
            else f.cross_entropy(net(x[idx]), y[idx], weight=w)
        )

        if method == "fedprox":
            loss += 0.005 * (parameters_to_vector(net.parameters()) - shared).square().sum()
        loss.backward()
        opt.step()


def train(data: list, test: Tensor, method: str, seed: int) -> list:
    import torch
    from torch.nn.utils import parameters_to_vector, vector_to_parameters

    torch.manual_seed(seed)
    dim = test.shape[1]
    md = method == "fedmd"
    models = [network(dim, j + 1 if md else 1).to(DEVICE) for j in range(len(data))]
    shared = parameters_to_vector(models[0].parameters()).detach()
    public = torch.cat([x[mask] for x, _, mask in data]) if md else None
    local = clients(models, data, method)
    counts = torch.tensor([len(v[1]) for v in local], device=DEVICE, dtype=torch.float32)
    size = sum(p.numel() * 4 for m in models for p in m.parameters()) if md else shared.numel() * 4
    rows = []
    for r in range(0 if md else 1, max(CHECKS) + 1):
        if md and r:
            target = torch.stack([net(public).detach() for net in models]).mean(0)
        updates = []
        for net, client in zip(models, local, strict=True):
            update(net, client, (method, r, shared), (public, target if md and r else None))
            if not md:
                updates.append(parameters_to_vector(net.parameters()).detach())
        if method == "sentinel":
            delta = torch.stack(updates) - shared
            norms = delta.norm(dim=1, keepdim=True).clamp_min(1e-8)
            shared = shared + norms.mean() * (delta / norms).mean(0)
        elif not md:
            shared = counts @ torch.stack(updates) / counts.sum()
        if r in CHECKS:
            with torch.no_grad():
                if md:
                    scores = torch.stack([net(test).softmax(1)[:, 1] for net in models]).mean(0)
                    wire = (
                        size
                        + public.numel() * 4 * (len(data) + 1)
                        + 2 * r * len(data) * target.numel() * 4
                    )
                else:
                    vector_to_parameters(shared.clone(), models[0].parameters())
                    scores = models[0](test).softmax(1)[:, 1]
                    wire = 2 * r * len(data) * size
            rows.append((scores, {"method": method, "round": r, "wire": wire, "release": size + 8}))
    return rows


def evaluate(ctx: CompactContext, setup: tuple) -> list:
    index, case = setup
    proxies = _proxies(ctx, donor_variant())
    data = source_data(ctx, proxies, (index, "iid10" if case == "iid10" else "clean"))
    if len(data) != CLIENTS:
        raise ValueError("Unexpected number of sources")
    test = features(ctx.held.windows).to(DEVICE)
    rows = []
    for name in ("fedavg", "fedprox", "fedmd", "sentinel"):
        for scores, meta in train(data, test, name, 1701 + index):
            rows.append(
                {
                    "case": case,
                    "recipient": str(ctx.rotation.recipient),
                    "seed": int(ctx.rotation.seed),
                    "donor": sum(v.payload for v in proxies),
                    **meta,
                    **measure(ctx, scores),
                }
            )
    return rows


def worker(job: tuple) -> list:
    return evaluate(*job)


def main() -> None:
    import torch

    torch.set_num_threads(1)
    verify_development_data()
    p = load_programs()
    groups = build_components(p)
    jobs = []
    for i, m in enumerate(reproduce_splits(p).manifests):
        cases = []
        if rotation_support(p, m).supported:
            cases.extend([("clean", m), ("iid10", m)])
        excluded, _ = select(p, groups, m, "Mirai")
        if excluded:
            cases.append(("excluded", excluded))
        for case, manifest in cases:
            screen = _screen_all(
                p, SplitReport(components=ItemCount(len(groups)), manifests=(manifest,))
            )
            ctx = rotation_context(
                p, manifest, frozenset(passed_senders(screen, manifest.rotation))
            )
            jobs.append((ctx, (i, case)))
    rows = []
    if MINIBATCH:
        with ProcessPoolExecutor(4) as pool:
            for group in pool.map(worker, jobs):
                rows.extend(group)
                print("completed", len(rows), flush=True)
        dest = Path("outputs/minibatch.json")
    else:
        for job in jobs:
            rows.extend(worker(job))
            print("completed", len(rows), flush=True)
        dest = Path("outputs/expanded.json")
    dest.write_text(json.dumps(rows, allow_nan=False, indent=2) + chr(10))


if __name__ == "__main__":
    main()
