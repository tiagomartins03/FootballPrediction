"""Probabilistic evaluation metrics for H/D/A predictions.

All functions take:
    y_true: array of labels in {"H", "D", "A"}
    probs:  (n, 3) array of probabilities in the order OUTCOMES = ["H", "D", "A"]
"""

from __future__ import annotations

import numpy as np

from fp.config import OUTCOMES


def one_hot(y_true) -> np.ndarray:
    idx = np.array([OUTCOMES.index(y) for y in y_true])
    out = np.zeros((len(idx), len(OUTCOMES)))
    out[np.arange(len(idx)), idx] = 1.0
    return out


def log_loss(y_true, probs, eps: float = 1e-15) -> float:
    p = np.clip(np.asarray(probs, dtype=float), eps, 1.0)
    return float(-np.mean(np.sum(one_hot(y_true) * np.log(p), axis=1)))


def brier(y_true, probs) -> float:
    return float(np.mean(np.sum((np.asarray(probs) - one_hot(y_true)) ** 2, axis=1)))


def rps(y_true, probs) -> float:
    """Ranked Probability Score: the standard metric for football outcomes because the classes
    are ordered (home win > draw > away win). Lower is better."""
    cum_p = np.cumsum(np.asarray(probs, dtype=float), axis=1)[:, :-1]
    cum_o = np.cumsum(one_hot(y_true), axis=1)[:, :-1]
    return float(np.mean(np.sum((cum_p - cum_o) ** 2, axis=1) / (len(OUTCOMES) - 1)))


def accuracy(y_true, probs) -> float:
    pred = np.array(OUTCOMES)[np.argmax(np.asarray(probs), axis=1)]
    return float(np.mean(pred == np.asarray(y_true)))


def evaluate(y_true, probs) -> dict[str, float]:
    return {
        "log_loss": round(log_loss(y_true, probs), 4),
        "brier": round(brier(y_true, probs), 4),
        "rps": round(rps(y_true, probs), 4),
        "accuracy": round(accuracy(y_true, probs), 4),
        "n": int(len(y_true)),
    }


def implied_probabilities(odds_home, odds_draw, odds_away) -> np.ndarray:
    """Decimal odds -> probabilities with the bookmaker margin removed (proportional method)."""
    raw = 1.0 / np.column_stack([odds_home, odds_draw, odds_away]).astype(float)
    return raw / raw.sum(axis=1, keepdims=True)
