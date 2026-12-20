"""Full-batch FedAvg and FedProx with a release near the compact byte budget."""

import json
from pathlib import Path

import numpy as np
from docs.validation.challengers import evaluate, features

from fedcueguard.datasets.programs import load_programs, verify_development_data
from fedcueguard.datasets.splits import reproduce_splits
from fedcueguard.experiment.compact import _proxies, donor_variant, rotation_context
from fedcueguard.experiment.screen import screen_senders
from fedcueguard.experiment.support import passed_senders, rotation_support


def compare(ctx: object, seed: int) -> list:
    import torch
    from torch import nn
    from torch.nn.utils import parameters_to_vector, vector_to_parameters

    proxies = _proxies(ctx, donor_variant())
    data = []
    for panel, proxy in zip(ctx.sites.panels, proxies, strict=True):
        x = features(panel.windows).cuda()
        y = torch.tensor(np.repeat(proxy.groups, panel.lengths), device="cuda", dtype=torch.long)
        weights = y.bincount(minlength=2).float().clamp_min(1).reciprocal()
        data.append((x, y, weights))
    test = features(ctx.held.windows).cuda()
    rows = []
    for mu in (0.0, 0.01):
        torch.manual_seed(seed)
        model = nn.Sequential(nn.Linear(test.shape[1], 13), nn.ReLU(), nn.Linear(13, 2)).cuda()
        shared = parameters_to_vector(model.parameters()).detach().clone()
        size = shared.numel() * shared.element_size()
        for r in range(1, 101):
            updates = []
            for x, y, weights in data:
                vector_to_parameters(shared.clone(), model.parameters())
                opt = torch.optim.Adam(model.parameters(), lr=0.01, fused=True)
                for _ in range(5):
                    opt.zero_grad()
                    loss = nn.functional.cross_entropy(model(x), y, weight=weights)
                    if mu:
                        loss += (
                            mu
                            / 2
                            * (parameters_to_vector(model.parameters()) - shared).square().sum()
                        )
                    loss.backward()
                    opt.step()
                updates.append(parameters_to_vector(model.parameters()).detach() * len(y))
            shared = sum(updates) / sum(len(y) for _, y, _ in data)
            if r in (2, 25, 100):
                vector_to_parameters(shared.clone(), model.parameters())
                scores = model(test).softmax(1)[:, 1].detach().cpu().numpy()
                meta = {
                    "mu": mu,
                    "round": r,
                    "release": size + 8,
                    "wire": 2 * r * size * len(data),
                    "donor": sum(p.payload for p in proxies),
                    "seed": int(ctx.rotation.seed),
                    "recipient": str(ctx.rotation.recipient),
                }
                rows.append(evaluate(ctx, scores, meta))
    return rows


def main() -> None:
    verify_development_data()
    p = load_programs()
    splits = reproduce_splits(p)
    screen = screen_senders(p, splits)
    rows = []
    for i, m in enumerate(splits.manifests):
        if rotation_support(p, m).supported:
            ctx = rotation_context(p, m, frozenset(passed_senders(screen, m.rotation)))
            rows.extend(compare(ctx, 1701 + i))
            Path("outputs/cuda_control.json").write_text(
                json.dumps(rows, allow_nan=False, indent=2) + "\n"
            )


if __name__ == "__main__":
    main()
