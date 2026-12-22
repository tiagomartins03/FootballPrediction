import pandas as pd
import pytest

from fp.ml.elo import EloParams, compute_elo, expected_home_score, goal_diff_multiplier


def _matches(rows):
    return pd.DataFrame(
        rows,
        columns=[
            "match_id",
            "season",
            "match_date",
            "home_team_id",
            "away_team_id",
            "home_goals",
            "away_goals",
        ],
    )


def test_expected_score_with_home_advantage():
    assert expected_home_score(1500, 1500, 0) == pytest.approx(0.5)
    assert expected_home_score(1500, 1500, 60) > 0.5


def test_goal_diff_multiplier():
    assert goal_diff_multiplier(0) == 1.0
    assert goal_diff_multiplier(1) == 1.0
    assert goal_diff_multiplier(2) == 1.5
    assert goal_diff_multiplier(-4) == pytest.approx(15 / 8)


def test_pre_match_ratings_do_not_include_the_match():
    df = _matches(
        [
            ("m1", "2425", "2024-08-10", "ARS", "CHE", 3, 0),
            ("m2", "2425", "2024-08-17", "CHE", "ARS", 0, 1),
        ]
    )
    elo_match, elo_current = compute_elo(df, EloParams())
    first = elo_match.set_index("match_id").loc["m1"]
    assert first.home_elo_pre == 1500 and first.away_elo_pre == 1500
    second = elo_match.set_index("match_id").loc["m2"]
    assert second.away_elo_pre > 1500 > second.home_elo_pre  # ARS gained, CHE lost
    current = elo_current.set_index("team_id")["elo"]
    assert current["ARS"] > current["CHE"]
    assert current.sum() == pytest.approx(3000)  # zero-sum within a season


def test_season_regression_pulls_to_mean():
    df = _matches(
        [
            ("m1", "2324", "2024-05-01", "ARS", "CHE", 5, 0),
            ("m2", "2425", "2024-08-10", "ARS", "CHE", 0, 0),
        ]
    )
    params = EloParams(season_regression=0.5)
    elo_match, _ = compute_elo(df, params)
    m1 = elo_match.set_index("match_id").loc["m1"]
    m2 = elo_match.set_index("match_id").loc["m2"]
    # ARS rating after m1
    delta = params.k_factor * goal_diff_multiplier(5) * (1 - m1.home_elo_expected)
    ars_after_m1 = 1500 + delta
    # Between seasons the gap to the mean (1500) is halved
    assert m2.home_elo_pre == pytest.approx(1500 + (ars_after_m1 - 1500) * 0.5)
