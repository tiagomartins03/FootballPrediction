# Data dictionary (gold)

## fct_match_features — one row per played match

| Column | Type | Description |
|---|---|---|
| match_id | varchar | Hash of season, date, home and away team |
| season | varchar | Season code (2425 = 2024/25) |
| match_date | date | Match date |
| home_team_id / away_team_id | varchar | Canonical 3-letter team ids |
| home_goals / away_goals | int | **Target** – full-time goals |
| result | varchar | **Target** – H / D / A |
| odds_home / odds_draw / odds_away | double | Bet365 decimal odds (benchmark only, not features) |
| book_p_home / book_p_draw / book_p_away | double | Implied probabilities, margin removed |
| f_home_elo / f_away_elo | double | Elo before kick-off |
| f_elo_diff | double | Home Elo − away Elo |
| f_elo_home_expected | double | Elo expected score for the home side (with home advantage) |
| f_{side}_prior_matches | int | Matches played before this one |
| f_{side}_{metric}_l{N} | double | Average of `metric` over the team's previous N matches |
| f_{side}_venue_points_l5 | double | Points per game in the last 5 matches at the same venue (home/away) |
| f_{side}_days_rest | int | Days since previous match (capped at 30) |
| f_diff_points_l5, f_diff_goal_diff_l5, f_diff_shots_on_target_l5 | double | Home minus away form |

`side` ∈ {home, away}; `N` ∈ {5, 10}; `metric` ∈ goals_for, goals_against, shots_for,
shots_against, shots_on_target_for, shots_on_target_against, corners_for, corners_against,
fouls_committed, fouls_suffered, yellow_cards, red_cards, points.

Windows and metrics are configured in `dbt/dbt_project.yml` (`form_windows`, `form_metrics`).
Any column starting with `f_` is automatically used as a model feature.

## fct_fixture_features — one row per upcoming fixture

Same `f_` columns, computed from each team's **current** form (after its latest match) and
current Elo, plus fixture date, teams and pre-match odds.
