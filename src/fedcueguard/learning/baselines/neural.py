from __future__ import annotations

import math
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

import numpy as np

from fedcueguard.config import study_config
from fedcueguard.types import BaselineMethod, ByteCount, FloatMatrix, FloatVector, ItemCount, Seed

if TYPE_CHECKING:
    from torch import Tensor
    from torch.nn import Linear, Sequential
    from torch.optim import AdamW


@dataclass(frozen=True, slots=True)
class Samples:
    features: Tensor
    targets: Tensor
    alignment: Tensor


@dataclass(frozen=True, slots=True)
class _Mentor:
    teacher: Sequential
    projection: Linear


@dataclass(frozen=True, slots=True)
class _Client:
    model: Sequential
    x: Tensor
    y: Tensor
    weights: Tensor
    optimizer: AdamW
    mentor: _Mentor | None


@dataclass(frozen=True, slots=True)
class _Round:
    method: BaselineMethod
    number: ItemCount
    shared: Tensor
    public: Tensor | None


@dataclass(frozen=True, slots=True)
class Prediction:
    scores: FloatVector
    release: ByteCount
    wire: ByteCount


def features(windows: FloatMatrix) -> Tensor:
    import torch

    return torch.tensor(np.sign(windows) * np.log1p(np.abs(windows)), dtype=torch.float32)


def _network(dim: ItemCount, scale: ItemCount) -> Sequential:
    from torch import nn

    width = study_config().baselines.width * scale
    mid = width // 2
    return nn.Sequential(
        nn.Linear(dim, width),
        nn.ReLU(),
        nn.Linear(width, mid),
        nn.ReLU(),
        nn.Linear(mid, mid // 2),
        nn.ReLU(),
        nn.Linear(mid // 2, 2),
    )


def _client(data: Samples, model: Sequential, method: BaselineMethod) -> _Client:
    from torch import nn, optim

    rules = study_config().baselines
    x, y = data.features, data.targets
    if method is BaselineMethod.DISTILL:
        x, y = x[~data.alignment], y[~data.alignment]
    weights = y.bincount(minlength=2).float().clamp_min(1).reciprocal()
    params = list(model.parameters())
    mentor = None
    if method is BaselineMethod.MENTOR:
        mentor = _Mentor(
            _network(ItemCount(x.shape[1]), ItemCount(2)), nn.Linear(rules.width, rules.width // 2)
        )
        params.extend(mentor.teacher.parameters())
        params.extend(mentor.projection.parameters())
    optimizer = optim.AdamW(params, lr=rules.rate, weight_decay=rules.decay, fused=False)
    return _Client(model, x, y, weights, optimizer, mentor)


def _forward(network: Callable[[Tensor], Tensor], x: Tensor) -> Tensor:
    return network(x)


def _mentor_loss(client: _Client, mentor: _Mentor, idx: Tensor, number: ItemCount) -> Tensor:
    from torch.nn import functional as f

    rules = study_config().baselines
    x, y = client.x[idx], client.y[idx]
    s: Tensor = _forward(client.model[:4], x)
    t: Tensor = _forward(mentor.teacher[:4], x)
    a: Tensor = _forward(client.model[4:], s)
    b: Tensor = _forward(mentor.teacher[4:], t)
    temp = rules.temperature * math.pow(rules.cooling, number / rules.cooling_rounds)
    kd = f.kl_div((a / temp).log_softmax(1), (b.detach() / temp).softmax(1), reduction="batchmean")
    kd = kd + f.kl_div(
        (b / temp).log_softmax(1), (a.detach() / temp).softmax(1), reduction="batchmean"
    )
    z = mentor.projection.forward(t)
    match = f.mse_loss(z, s) + rules.cosine * (1 - f.cosine_similarity(z, s).mean())
    return (
        f.cross_entropy(a, y, weight=client.weights)
        + f.cross_entropy(b, y, weight=client.weights)
        + rules.distill * (kd * math.pow(temp, 2))
        + rules.match * match
    )


class _Optimizer(Protocol):
    def step(self) -> None: ...


def _minimize(loss: Tensor, optimizer: _Optimizer) -> None:
    import torch

    torch.autograd.backward(loss)
    optimizer.step()


def _update(client: _Client, state: _Round, target: Tensor | None) -> None:
    import torch
    from torch.nn import functional as f
    from torch.nn.utils import parameters_to_vector, vector_to_parameters

    rules = study_config().baselines
    opt = client.optimizer
    if state.public is None:
        vector_to_parameters(state.shared.clone(), client.model.parameters())
        opt.state.clear()
    elif target is not None:
        opt.zero_grad()
        _minimize(f.mse_loss(_forward(client.model, state.public), target), opt)
    order = torch.randperm(len(client.y))
    for offset in range(0, len(order), rules.batch):
        idx = order[offset : offset + rules.batch]
        opt.zero_grad()
        if client.mentor is not None:
            loss = _mentor_loss(client, client.mentor, idx, state.number)
        else:
            loss = f.cross_entropy(
                _forward(client.model, client.x[idx]), client.y[idx], weight=client.weights
            )
        if state.method is BaselineMethod.PROX:
            loss = (
                loss
                + rules.proximal
                * (parameters_to_vector(client.model.parameters()) - state.shared).square().sum()
            )
        _minimize(loss, opt)


class _Rows(Protocol):
    def norm(self, *, dim: ItemCount) -> Tensor: ...


def _lengths(rows: _Rows) -> Tensor:
    return rows.norm(dim=ItemCount(1)).unsqueeze(1)


def _advance(clients: list[_Client], state: _Round, counts: Tensor) -> Tensor:
    import torch
    from torch.nn.utils import parameters_to_vector

    target = None
    if state.public is not None and state.number:
        target = torch.stack([_forward(c.model, state.public).detach() for c in clients]).mean(0)
    for c in clients:
        _update(c, state, target)
    if state.public is not None:
        return state.shared
    updates = torch.stack([parameters_to_vector(c.model.parameters()).detach() for c in clients])
    if state.method is BaselineMethod.MENTOR:
        delta = updates - state.shared
        norms = _lengths(delta).clamp_min(study_config().baselines.norm_floor)
        return state.shared + norms.mean() * (delta / norms).mean(0)
    return counts @ updates / counts.sum()


def _predict(clients: list[_Client], test: Tensor, state: _Round) -> Prediction:
    import torch
    from torch.nn.utils import vector_to_parameters

    shared = state.shared
    public = state.public
    with torch.no_grad():
        if public is not None:
            scores = torch.stack([_forward(c.model, test).softmax(1)[:, 1] for c in clients]).mean(
                0
            )
            size = sum(p.numel() * p.element_size() for c in clients for p in c.model.parameters())
            wire = (
                size
                + public.nbytes * (len(clients) + 1)
                + 2 * state.number * len(clients) * len(public) * 2 * public.element_size()
            )
        else:
            vector_to_parameters(shared.clone(), clients[0].model.parameters())
            scores = _forward(clients[0].model, test).softmax(1)[:, 1]
            size = shared.nbytes
            wire = 2 * state.number * len(clients) * size
    return Prediction(
        scores.numpy().astype(np.float64),
        ByteCount(size + np.dtype(np.float64).itemsize),
        ByteCount(wire),
    )


def train_neural(
    data: list[Samples], test: Tensor, method: BaselineMethod, seed: Seed
) -> Iterator[Prediction]:
    import torch
    from torch.nn.utils import parameters_to_vector

    torch.default_generator.manual_seed(seed)
    md = method is BaselineMethod.DISTILL
    models = [
        _network(ItemCount(test.shape[1]), ItemCount(i + 1 if md else 1)) for i in range(len(data))
    ]
    shared = parameters_to_vector(models[0].parameters()).detach()
    public = torch.cat([d.features[d.alignment] for d in data]) if md else None
    clients = [_client(d, m, method) for d, m in zip(data, models, strict=True)]
    counts = torch.tensor([len(c.y) for c in clients], dtype=torch.float32)
    rounds = study_config().baselines.rounds
    for number in range(0 if md else 1, rounds + 1):
        shared = _advance(clients, _Round(method, ItemCount(number), shared, public), counts)
        if number:
            yield _predict(clients, test, _Round(method, ItemCount(number), shared, public))
