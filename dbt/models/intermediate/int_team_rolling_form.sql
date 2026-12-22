-- PRE-MATCH form for each team in each match.
-- Every window ends at "1 preceding": the match itself is never part of its own features.
-- This is the core anti-leakage rule of the project (see tests/assert_first_match_has_no_history.sql).
{% set windows = var('form_windows') %}
{% set metrics = var('form_metrics') %}

with team_matches as (
    select * from {{ ref('int_team_matches') }}
)

select
    match_id,
    season,
    match_date,
    team_id,
    is_home,

    count(*) over (
        partition by team_id order by match_date, match_id
        rows between unbounded preceding and 1 preceding
    ) as prior_matches,

    date_diff(
        'day',
        lag(match_date) over (partition by team_id order by match_date, match_id),
        match_date
    ) as days_rest,

    {% for w in windows %}
    {% for m in metrics %}
    avg({{ m }}) over (
        partition by team_id order by match_date, match_id
        rows between {{ w }} preceding and 1 preceding
    ) as {{ m }}_l{{ w }},
    {% endfor %}
    {% endfor %}

    -- same-venue form (home form for home team, away form for away team), last 5 at that venue
    avg(points) over (
        partition by team_id, is_home order by match_date, match_id
        rows between 5 preceding and 1 preceding
    ) as venue_points_l5

from team_matches
