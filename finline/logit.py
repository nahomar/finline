"""Logistic regression, the workhorse of credit scoring: fitted offline, scored in plain Python.

Why this and not a deep network: a bank must tell a refused person why. A logistic model's score
is a sum of parts, one per fact, so the parts that lowered it are the reasons. It scores in about a
microsecond on one core, so 100 million people a day is a fraction of one machine. Gradient-boosted
trees (`boosted.py`) run beside it as a silent challenger, to show whether anything is being missed.

Fitting needs numpy (requirements-train.txt). Scoring needs nothing beyond Python.
"""
from __future__ import annotations

import json
import math
from pathlib import Path


def fit(rows: list[list[float]], labels: list[int], names: list[str], l2: float = 1.0, iterations: int = 30) -> dict:
    """Iteratively reweighted least squares on standardised features, with a small ridge penalty."""
    import numpy as np
    X = np.asarray(rows, dtype=float)
    y = np.asarray(labels, dtype=float)
    if X.ndim != 2 or len(X) != len(y) or len(X) < 50:
        raise ValueError("Need at least 50 rows, each with every feature, and one label per row.")
    if y.min() == y.max():
        raise ValueError("The labels must include both outcomes.")
    mean, scale = X.mean(axis=0), X.std(axis=0)
    scale[scale == 0] = 1.0
    Z = np.hstack([np.ones((len(X), 1)), (X - mean) / scale])
    w = np.zeros(Z.shape[1])
    penalty = np.eye(Z.shape[1]) * l2
    penalty[0, 0] = 0.0                                   # the intercept is not shrunk
    for _ in range(iterations):
        p = 1.0 / (1.0 + np.exp(-(Z @ w)))
        weights = np.clip(p * (1 - p), 1e-6, None)
        gradient = Z.T @ (y - p) - penalty @ w
        hessian = Z.T @ (Z * weights[:, None]) + penalty
        step = np.linalg.solve(hessian, gradient)
        w += step
        if np.max(np.abs(step)) < 1e-8:
            break
    return {"kind": "logistic", "features": list(names), "mean": mean.tolist(), "scale": scale.tolist(),
            "intercept": float(w[0]), "coef": w[1:].tolist(), "people": int(len(X)),
            "positive_share": round(float(y.mean()), 4)}


def parts(model: dict, x: list[float]) -> list[float]:
    """Each feature's share of the log-odds, measured from the average person."""
    return [c * (v - m) / s for c, v, m, s in zip(model["coef"], x, model["mean"], model["scale"])]


def predict(model: dict, x: list[float]) -> float:
    z = model["intercept"] + sum(parts(model, x))
    return 1.0 / (1.0 + math.exp(-max(-40.0, min(40.0, z))))


def auc(scores: list[float], labels: list[int]) -> float:
    pos = [s for s, y in zip(scores, labels) if y]
    neg = [s for s, y in zip(scores, labels) if not y]
    if not pos or not neg:
        return float("nan")
    ranked = sorted((s, y) for s, y in zip(scores, labels))
    rank_sum, i = 0.0, 0
    while i < len(ranked):
        j = i
        while j + 1 < len(ranked) and ranked[j + 1][0] == ranked[i][0]:
            j += 1
        rank = (i + j) / 2 + 1
        rank_sum += rank * sum(1 for k in range(i, j + 1) if ranked[k][1])
        i = j + 1
    return (rank_sum - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def save(model: dict, path: str | Path) -> None:
    Path(path).write_text(json.dumps(model, indent=1))


def load(path: str | Path) -> dict:
    model = json.loads(Path(path).read_text())
    if model.get("kind") != "logistic" or len(model["coef"]) != len(model["features"]):
        raise ValueError("Not a FINline logistic model file.")
    return model
