"""Outcome models. Both expose predict_proba(X) -> (n, 3) in OUTCOMES order (H, D, A)."""

from __future__ import annotations

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from scipy.stats import poisson
from sklearn.impute import SimpleImputer
from sklearn.linear_model import PoissonRegressor
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler

from fp.config import OUTCOMES

FEATURE_PREFIX = "f_"


def feature_columns(df: pd.DataFrame) -> list[str]:
    """Feature columns are produced by dbt with the 'f_' prefix (see fct_match_features)."""
    cols = [c for c in df.columns if c.startswith(FEATURE_PREFIX)]
    if not cols:
        raise ValueError("No feature columns (prefix 'f_') found in the gold table")
    return sorted(cols)


def _regressor() -> Pipeline:
    return make_pipeline(
        SimpleImputer(strategy="median"),
        StandardScaler(),
        PoissonRegressor(alpha=1.0, max_iter=1000),
    )


def outcome_probs_from_goals(lam_home: np.ndarray, lam_away: np.ndarray, max_goals: int = 10) -> np.ndarray:
    """Independent Poisson score matrix -> P(home win), P(draw), P(away win)."""
    goals = np.arange(max_goals + 1)
    ph = poisson.pmf(goals[None, :], lam_home[:, None])  # (n, g)
    pa = poisson.pmf(goals[None, :], lam_away[:, None])  # (n, g)
    matrix = ph[:, :, None] * pa[:, None, :]  # (n, home goals, away goals)
    home = np.tril(np.ones((max_goals + 1, max_goals + 1)), k=-1)  # i > j
    draw = np.eye(max_goals + 1)
    p_home = (matrix * home).sum(axis=(1, 2))
    p_draw = (matrix * draw).sum(axis=(1, 2))
    p_away = (matrix * home.T).sum(axis=(1, 2))
    probs = np.column_stack([p_home, p_draw, p_away])
    return probs / probs.sum(axis=1, keepdims=True)


class PoissonOutcomeModel:
    """Two Poisson GLMs (home goals, away goals) -> score matrix -> H/D/A probabilities."""

    name = "poisson"

    def __init__(self, max_goals: int = 10):
        self.max_goals = max_goals
        self.home_model = _regressor()
        self.away_model = _regressor()
        self.features: list[str] = []

    def fit(self, df: pd.DataFrame, features: list[str]) -> PoissonOutcomeModel:
        self.features = features
        self.home_model.fit(df[features], df["home_goals"])
        self.away_model.fit(df[features], df["away_goals"])
        return self

    def expected_goals(self, df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
        return self.home_model.predict(df[self.features]), self.away_model.predict(df[self.features])

    def predict_proba(self, df: pd.DataFrame) -> np.ndarray:
        lam_h, lam_a = self.expected_goals(df)
        return outcome_probs_from_goals(lam_h, lam_a, self.max_goals)


class LightGBMOutcomeModel:
    """Multiclass gradient boosting on the same features (NaNs handled natively)."""

    name = "lightgbm"

    def __init__(self, random_state: int = 42):
        self.model = LGBMClassifier(
            objective="multiclass",
            n_estimators=300,
            learning_rate=0.03,
            num_leaves=15,
            min_child_samples=30,
            subsample=0.8,
            subsample_freq=1,
            colsample_bytree=0.8,
            reg_lambda=1.0,
            random_state=random_state,
            verbose=-1,
        )
        self.features: list[str] = []

    def fit(self, df: pd.DataFrame, features: list[str]) -> LightGBMOutcomeModel:
        self.features = features
        y = df["result"].map({o: i for i, o in enumerate(OUTCOMES)})
        self.model.fit(df[features], y)
        return self

    def predict_proba(self, df: pd.DataFrame) -> np.ndarray:
        return self.model.predict_proba(df[self.features])

    def feature_importance(self, top: int = 15) -> dict[str, int]:
        imp = pd.Series(self.model.feature_importances_, index=self.features).sort_values(ascending=False)
        return {k: int(v) for k, v in imp.head(top).items()}
