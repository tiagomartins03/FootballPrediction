"""Elo ratings for Premier League teams.

Elo is inherently sequential (each match updates the ratings used by the next one), so it
is computed in pandas after the Spark step and written back to silver:

    silver/elo_match/elo_match.parquet      pre-match ratings for every match (no leakage:
                                            ratings *before* kick-off)
    silver/elo_current/elo_current.parquet  latest rating per team, used for upcoming fixtures

Variant used: standard Elo with home advantage, a goal-difference multiplier and regression
to the mean between seasons (promoted teams start at the mean of the relegated teams'
ratings, which is a good prior for newly promoted sides).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import pandas as pd

from fp.config import get_paths, load_settings

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class EloParams:
    initial_rating: float = 1500.0
    k_factor: float = 20.0
    home_advantage: float = 60.0
    season_regression: float = 0.33


def expected_home_score(home_rating: float, away_rating: float, home_advantage: float) -> float:
    return 1.0 / (1.0 + 10 ** ((away_rating - (home_rating + home_advantage)) / 400.0))


def goal_diff_multiplier(goal_diff: int) -> float:
    gd = abs(goal_diff)
    if gd <= 1:
        return 1.0
    if gd == 2:
        return 1.5
    return (11 + gd) / 8.0


def compute_elo(matches: pd.DataFrame, params: EloParams) -> tuple[pd.DataFrame, pd.DataFrame]:
    """matches needs: match_id, season, match_date, home_team_id, away_team_id, home_goals, away_goals."""
    df = matches.sort_values(["match_date", "match_id"]).reset_index(drop=True)
    ratings: dict[str, float] = {}
    last_season: str | None = None
    rows = []

    for m in df.itertuples(index=False):
        season = str(m.season)
        if last_season is not None and season != last_season:
            # New season: regress existing teams to the mean
            mean = sum(ratings.values()) / len(ratings)
            ratings = {t: r + params.season_regression * (mean - r) for t, r in ratings.items()}
            season_teams = set(df.loc[df["season"].astype(str) == season, "home_team_id"])
            relegated = [r for t, r in ratings.items() if t not in season_teams]
            promoted_start = (sum(relegated) / len(relegated)) if relegated else params.initial_rating
            for t in season_teams - ratings.keys():
                ratings[t] = promoted_start
        last_season = season

        h = ratings.setdefault(m.home_team_id, params.initial_rating)
        a = ratings.setdefault(m.away_team_id, params.initial_rating)
        exp_home = expected_home_score(h, a, params.home_advantage)
        rows.append(
            {
                "match_id": m.match_id,
                "home_elo_pre": h,
                "away_elo_pre": a,
                "home_elo_expected": exp_home,
            }
        )

        actual_home = 1.0 if m.home_goals > m.away_goals else 0.5 if m.home_goals == m.away_goals else 0.0
        delta = params.k_factor * goal_diff_multiplier(m.home_goals - m.away_goals) * (actual_home - exp_home)
        ratings[m.home_team_id] = h + delta
        ratings[m.away_team_id] = a - delta

    elo_match = pd.DataFrame(rows)
    elo_current = pd.DataFrame(sorted(ratings.items(), key=lambda kv: -kv[1]), columns=["team_id", "elo"])
    if elo_current["elo"].isna().any() or elo_match.isna().any().any():
        raise ValueError("Elo ratings contain NaN")
    return elo_match, elo_current


def run() -> None:
    paths = get_paths()
    matches = pd.read_parquet(paths.silver / "matches")
    matches["season"] = matches["season"].astype(str)
    params = EloParams(**load_settings()["elo"])
    elo_match, elo_current = compute_elo(matches, params)

    for name, frame in (("elo_match", elo_match), ("elo_current", elo_current)):
        out_dir = paths.silver / name
        out_dir.mkdir(parents=True, exist_ok=True)
        frame.to_parquet(out_dir / f"{name}.parquet", index=False)
    # dbt-duckdb external models don't create parent folders: prepare gold for the next step
    paths.gold.mkdir(parents=True, exist_ok=True)
    log.info("Elo computed for %d matches; top team: %s", len(elo_match), elo_current.iloc[0].to_dict())
