-- CURRENT form per team: the same metrics as int_team_rolling_form, but the window ends at the
-- team's most recent match (inclusive). Used to build features for upcoming fixtures, so that
-- "form before the next match" is defined exactly like "form before a past match".
{% set windows = var('form_windows') %}
{% set metrics = var('form_metrics') %}

with team_matches as (
    select * from {{ ref('int_team_matches') }}
),

windowed as (
    select
        team_id,
        match_date,
        count(*) over (partition by team_id order by match_date, match_id
                       rows between unbounded preceding and current row) as prior_matches,
        {% for w in windows %}
        {% for m in metrics %}
        avg({{ m }}) over (
            partition by team_id order by match_date, match_id
            rows between {{ w - 1 }} preceding and current row
        ) as {{ m }}_l{{ w }},
        {% endfor %}
        {% endfor %}
        row_number() over (partition by team_id order by match_date desc, match_id desc) as rn
    from team_matches
),

venue as (
    select
        team_id,
        is_home,
        avg(points) over (
            partition by team_id, is_home order by match_date, match_id
            rows between 4 preceding and current row
        ) as venue_points_l5,
        row_number() over (partition by team_id, is_home order by match_date desc, match_id desc) as rn
    from team_matches
)

select
    w.* exclude (rn, match_date),
    w.match_date                                     as last_match_date,
    vh.venue_points_l5                               as home_venue_points_l5,
    va.venue_points_l5                               as away_venue_points_l5
from windowed w
left join venue vh on vh.team_id = w.team_id and vh.is_home and vh.rn = 1
left join venue va on va.team_id = w.team_id and not va.is_home and va.rn = 1
where w.rn = 1
