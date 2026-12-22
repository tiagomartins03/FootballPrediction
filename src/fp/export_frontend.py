"""Export predictions per season and round as JSON for the React app in frontend/.

History is a walk-forward backtest: every season is predicted by models trained only on the
seasons before it (the first season is burn-in), so no prediction has seen its own result.
Upcoming fixtures use the saved production models, as in fp.ml.predict.

football-data.co.uk has no round number, so it comes from openfootball (public domain),
joined on season + home team + away team, which is unique within a season.
"""

from __future__ import annotations

import csv
import json
import logging
import os
import re
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import requests
from scipy.stats import poisson

from fp.config import (
    OUTCOMES,
    REPO_ROOT,
    current_season_start_year,
    get_paths,
    load_settings,
    season_code,
    season_start_year,
)
from fp.ml.metrics import implied_probabilities
from fp.ml.models import LightGBMOutcomeModel, PoissonOutcomeModel, feature_columns
from fp.ml.train import load_training_data

log = logging.getLogger(__name__)

ROUNDS_URL = "https://raw.githubusercontent.com/openfootball/football.json/master/{season}/en.1.json"
ODDS = ["odds_home", "odds_draw", "odds_away"]


def season_label(code: str) -> str:
    return f"{season_start_year(code)}/{code[2:]}"


def normalise_team(name: str) -> str:
    return re.sub(r" A?FC$", "", name.strip())


def load_rounds(code: str) -> dict[tuple[str, str], int]:
    """(home_team_id, away_team_id) -> round. Finished seasons are cached in bronze."""
    path = get_paths().bronze / "rounds" / f"{code}.json"
    if code == season_code(current_season_start_year()) or not path.exists():
        url = ROUNDS_URL.format(season=f"{season_start_year(code)}-{code[2:]}")
        try:
            resp = requests.get(url, timeout=load_settings()["source"]["request_timeout_seconds"])
            resp.raise_for_status()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(resp.content)
        except requests.RequestException:
            if not path.exists():
                raise
            log.warning("Could not refresh rounds for %s, using the cached file", code)

    with open(get_paths().config_dir / "team_name_map.csv", encoding="utf-8") as f:
        ids = {r["team_name"]: r["team_id"] for r in csv.DictReader(f)}
    matches = json.loads(path.read_text(encoding="utf-8"))["matches"]
    return {
        (ids[normalise_team(m["team1"])], ids[normalise_team(m["team2"])]): int(m["round"].split()[-1])
        for m in matches
    }


def likely_scores(lam_home: float, lam_away: float, max_goals: int = 10) -> list[list[int]]:
    """Most likely score given each outcome (H, D, A), so the score always agrees with the pick."""
    goals = np.arange(max_goals + 1)
    matrix = np.outer(poisson.pmf(goals, lam_home), poisson.pmf(goals, lam_away))
    masks = [np.tril(matrix, -1), np.diag(np.diag(matrix)), np.triu(matrix, 1)]
    return [[int(i) for i in np.unravel_index(m.argmax(), m.shape)] for m in masks]


def _records(df: pd.DataFrame, poisson_model, lgbm_model, rounds: dict) -> list[dict]:
    p_poisson = poisson_model.predict_proba(df)
    p_lgbm = lgbm_model.predict_proba(df)
    probs = {"ensemble": (p_poisson + p_lgbm) / 2, "poisson": p_poisson, "lightgbm": p_lgbm}
    lam_h, lam_a = poisson_model.expected_goals(df)
    has_odds = df[ODDS].notna().all(axis=1).to_numpy()
    book = implied_probabilities(*(df[c] for c in ODDS))

    out = []
    for i, m in enumerate(df.to_dict("records")):
        key = (m["home_team_id"], m["away_team_id"])
        if key not in rounds:
            raise ValueError(f"No round found for {key} on {m['match_date']}")
        played = "result" in m
        out.append(
            {
                "round": rounds[key],
                "date": pd.Timestamp(m["match_date"]).strftime("%Y-%m-%d"),
                "time": m.get("kickoff_time"),
                "home": key[0],
                "away": key[1],
                "score": [int(m["home_goals"]), int(m["away_goals"])] if played else None,
                "result": OUTCOMES.index(m["result"]) if played else None,
                "probs": {k: [round(float(x), 4) for x in p[i]] for k, p in probs.items()},
                "book": [round(float(x), 4) for x in book[i]] if has_odds[i] else None,
                "likely": likely_scores(lam_h[i], lam_a[i]),
            }
        )
    return out


def run(output: Path | None = None) -> Path:
    settings = load_settings()["model"]
    paths = get_paths()
    default = os.getenv("FRONTEND_DATA_DIR", REPO_ROOT / "frontend" / "public" / "data")
    output = output or Path(default) / "predictions.json"

    df = load_training_data()
    features = feature_columns(df)
    codes = sorted(df["season"].unique(), key=season_start_year)
    teams = dict(zip(df["home_team_id"], df["home_team_name"], strict=True))

    seasons: dict[str, list[dict]] = {}
    trained_on: dict[str, int] = {}
    # codes[0] is burn-in and codes[1] is the first training season
    for pos in range(2, len(codes)):
        code = codes[pos]
        train, test = df[df["season"].isin(codes[1:pos])], df[df["season"] == code]
        p_model = PoissonOutcomeModel(max_goals=settings["max_goals"]).fit(train, features)
        l_model = LightGBMOutcomeModel(random_state=settings["random_state"]).fit(train, features)
        seasons[code] = _records(test, p_model, l_model, load_rounds(code))
        trained_on[code] = len(train)
        log.info("Backtest %s: trained on %d, predicted %d", code, len(train), len(test))

    fixtures_path = paths.gold / "fct_fixture_features.parquet"
    if fixtures_path.exists():
        # an empty dbt external model can be written as a single all-null row
        fixtures = pd.read_parquet(fixtures_path).dropna(subset=["home_team_id", "away_team_id"])
        if not fixtures.empty:
            current = season_code(current_season_start_year())
            bundle = joblib.load(paths.ml / "models" / "models.joblib")
            rows = _records(fixtures, bundle["poisson"], bundle["lightgbm"], load_rounds(current))
            seasons.setdefault(current, []).extend(rows)
            teams.update(zip(fixtures["home_team_id"], fixtures["home_team_name"], strict=True))
            teams.update(zip(fixtures["away_team_id"], fixtures["away_team_name"], strict=True))

    payload = {
        "generatedAt": datetime.now(UTC).isoformat(),
        "teams": teams,
        "seasons": [
            {
                "code": code,
                "label": season_label(code),
                "trainedOn": trained_on.get(code),
                "matches": sorted(rows, key=lambda r: (r["round"], r["date"], r["time"] or "", r["home"])),
            }
            for code, rows in sorted(seasons.items(), key=lambda kv: -season_start_year(kv[0]))
        ],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    log.info("Wrote %s (%d matches)", output, sum(len(r) for r in seasons.values()))
    return output
