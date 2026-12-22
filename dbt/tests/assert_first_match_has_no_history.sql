-- Anti-leakage test: a team's first match in the dataset has no previous matches,
-- so every rolling feature must be NULL. If this returns rows, a window includes the
-- current match (leakage).
select match_id, team_id, goals_for_l5, points_l5
from {{ ref('int_team_rolling_form') }}
where prior_matches = 0
  and (goals_for_l5 is not null or points_l5 is not null or days_rest is not null)
