-- Anti-leakage test: for a team's second match, the l5 averages must equal exactly the
-- stats of its first match (the only prior match). Any difference means the window is wrong.
with ranked as (
    select
        *,
        row_number() over (partition by team_id order by match_date, match_id) as n
    from {{ ref('int_team_matches') }}
),
first_match as (
    select team_id, goals_for, points from ranked where n = 1
),
second_match as (
    select r.match_id, r.team_id from ranked r where n = 2
)
select s.match_id, s.team_id
from second_match s
join first_match f on f.team_id = s.team_id
join {{ ref('int_team_rolling_form') }} rf on rf.match_id = s.match_id and rf.team_id = s.team_id
where rf.goals_for_l5 <> f.goals_for
   or rf.points_l5 <> f.points
