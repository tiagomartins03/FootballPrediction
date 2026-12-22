"""Predict upcoming fixtures with the saved production models."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

import joblib
import numpy as np
import pandas as pd

from fp.config import get_paths
from fp.ml.metrics import implied_probabilities

log = logging.getLogger(__name__)


def run() -> pd.DataFrame:
    paths = get_paths()
    fixtures_path = paths.gold / "fct_fixture_features.parquet"
    if not fixtures_path.exists():
        log.warning("No fixture features at %s", fixtures_path)
        return pd.DataFrame()

    # an empty dbt external model can be written as a single all-null row
    fixtures = pd.read_parquet(fixtures_path).dropna(subset=["home_team_id", "away_team_id"])
    if fixtures.empty:
        log.info("No upcoming fixtures to predict")
        return fixtures

    bundle = joblib.load(paths.ml / "models" / "models.joblib")
    p_poisson = bundle["poisson"].predict_proba(fixtures)
    p_lgbm = bundle["lightgbm"].predict_proba(fixtures)
    p_model = (p_poisson + p_lgbm) / 2
    lam_h, lam_a = bundle["poisson"].expected_goals(fixtures)

    out = fixtures[["match_date", "home_team_name", "away_team_name"]].copy()
    out[["p_home", "p_draw", "p_away"]] = np.round(p_model, 4)
    out["expected_home_goals"] = np.round(lam_h, 2)
    out["expected_away_goals"] = np.round(lam_a, 2)
    out["predicted_result"] = np.array(["H", "D", "A"])[p_model.argmax(axis=1)]

    has_odds = fixtures[["odds_home", "odds_draw", "odds_away"]].notna().all(axis=1)
    book = np.full((len(fixtures), 3), np.nan)
    if has_odds.any():
        book[has_odds.to_numpy()] = implied_probabilities(
            fixtures.loc[has_odds, "odds_home"],
            fixtures.loc[has_odds, "odds_draw"],
            fixtures.loc[has_odds, "odds_away"],
        )
    out[["book_p_home", "book_p_draw", "book_p_away"]] = np.round(book, 4)
    out["predicted_at"] = datetime.now(UTC).isoformat()

    pred_dir = paths.ml / "predictions"
    pred_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d")
    out.to_csv(pred_dir / f"predictions_{stamp}.csv", index=False)
    out.to_csv(pred_dir / "latest.csv", index=False)
    log.info("Predictions:\n%s", out.to_string(index=False))
    return out
