"""Train, evaluate against the bookmakers, and save the production models.

1. Temporal split: train on seasons before the test season, evaluate on the test season.
   The first season is a burn-in (Elo and rolling form need history) and is excluded.
2. Benchmark: bookmaker implied probabilities on the same test matches.
3. Refit on all finished matches and save the models used for next-round predictions.
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime

import joblib
import numpy as np
import pandas as pd

from fp.config import current_season_start_year, get_env, get_paths, load_settings, season_code
from fp.ml.metrics import evaluate, implied_probabilities
from fp.ml.models import LightGBMOutcomeModel, PoissonOutcomeModel, feature_columns

log = logging.getLogger(__name__)


def load_training_data() -> pd.DataFrame:
    path = get_paths().gold / "fct_match_features.parquet"
    df = pd.read_parquet(path)
    df["season"] = df["season"].astype(str)
    return df.sort_values(["match_date", "match_id"]).reset_index(drop=True)


def choose_test_season(seasons: list[str], configured: str | None) -> str:
    if configured:
        return str(configured)
    current = season_code(current_season_start_year())
    finished = [s for s in seasons if s != current]
    if not finished:
        raise ValueError("Need at least one finished season to evaluate")
    return finished[-1]


def run() -> dict:
    settings = load_settings()["model"]
    paths = get_paths()
    df = load_training_data()
    features = feature_columns(df)

    seasons = sorted(df["season"].unique(), key=lambda s: int(s[:2]))
    test_season = choose_test_season(seasons, settings.get("test_season"))
    burn_in = seasons[0]
    train = df[(df["season"] != burn_in) & (df["season"].map(lambda s: int(s[:2])) < int(test_season[:2]))]
    test = df[df["season"] == test_season]
    if train.empty or test.empty:
        raise ValueError(f"Not enough data: train={len(train)} test={len(test)} (test season {test_season})")
    log.info("Train %d matches, test %d matches (season %s)", len(train), len(test), test_season)

    poisson_model = PoissonOutcomeModel(max_goals=settings["max_goals"]).fit(train, features)
    lgbm_model = LightGBMOutcomeModel(random_state=settings["random_state"]).fit(train, features)

    y_test = test["result"].to_numpy()
    p_poisson = poisson_model.predict_proba(test)
    p_lgbm = lgbm_model.predict_proba(test)
    p_ensemble = (p_poisson + p_lgbm) / 2

    results = {
        "poisson": evaluate(y_test, p_poisson),
        "lightgbm": evaluate(y_test, p_lgbm),
        "ensemble": evaluate(y_test, p_ensemble),
    }
    has_odds = test[["odds_home", "odds_draw", "odds_away"]].notna().all(axis=1).to_numpy()
    if has_odds.any():
        p_book = implied_probabilities(
            test.loc[has_odds, "odds_home"],
            test.loc[has_odds, "odds_draw"],
            test.loc[has_odds, "odds_away"],
        )
        results["bookmaker"] = evaluate(y_test[has_odds], p_book)
    # Naive baseline: training-set outcome frequencies
    freq = train["result"].value_counts(normalize=True).reindex(["H", "D", "A"]).to_numpy()
    results["baseline_frequencies"] = evaluate(y_test, np.tile(freq, (len(test), 1)))

    metrics = {
        "trained_at": datetime.now(UTC).isoformat(),
        "env": get_env(),
        "test_season": test_season,
        "burn_in_season": burn_in,
        "n_train": int(len(train)),
        "n_features": len(features),
        "results": results,
        "lightgbm_top_features": lgbm_model.feature_importance(),
    }

    # Production models: refit on every finished match (all seasons except burn-in)
    full = df[df["season"] != burn_in]
    final_poisson = PoissonOutcomeModel(max_goals=settings["max_goals"]).fit(full, features)
    final_lgbm = LightGBMOutcomeModel(random_state=settings["random_state"]).fit(full, features)

    models_dir = paths.ml / "models"
    metrics_dir = paths.ml / "metrics"
    models_dir.mkdir(parents=True, exist_ok=True)
    metrics_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {"poisson": final_poisson, "lightgbm": final_lgbm, "features": features},
        models_dir / "models.joblib",
    )

    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    payload = json.dumps(metrics, indent=2)
    (metrics_dir / f"metrics_{stamp}.json").write_text(payload, encoding="utf-8")
    (metrics_dir / "latest.json").write_text(payload, encoding="utf-8")

    log.info("Evaluation on %s:\n%s", test_season, pd.DataFrame(results).T.to_string())
    return metrics
