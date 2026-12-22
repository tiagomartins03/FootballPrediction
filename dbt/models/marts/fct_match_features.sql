{{ config(location=gold_location('fct_match_features')) }}

-- GOLD: one row per played match with PRE-MATCH features (prefix f_) + targets.
-- Consumed by fp.ml.train. Targets (result, goals) and odds are NOT features.
with matches as (
    select * from {{ ref('stg_matches') }}
),
form as (
    select * from {{ ref('int_team_rolling_form') }}
),
elo as (
    select * from {{ ref('stg_elo_match') }}
)

select
    -- identifiers
    m.match_id,
    m.season,
    m.match_date,
    m.home_team_id,
    m.away_team_id,
    m.home_team_name,
    m.away_team_name,

    -- targets
    m.home_goals,
    m.away_goals,
    m.result,

    -- bookmaker benchmark (not used as features)
    m.odds_home,
    m.odds_draw,
    m.odds_away,
    {{ implied_prob('odds_home', 'm') }} as book_p_home,
    {{ implied_prob('odds_draw', 'm') }} as book_p_draw,
    {{ implied_prob('odds_away', 'm') }} as book_p_away,

    -- Elo (ratings before kick-off)
    e.home_elo_pre                     as f_home_elo,
    e.away_elo_pre                     as f_away_elo,
    e.home_elo_pre - e.away_elo_pre    as f_elo_diff,
    e.home_elo_expected                as f_elo_home_expected,

    -- rolling form
    {{ form_features('h', 'home') }},
    {{ form_features('a', 'away') }},

    -- venue form, rest, differences
    h.venue_points_l5                                         as f_home_venue_points_l5,
    a.venue_points_l5                                         as f_away_venue_points_l5,
    least(h.days_rest, {{ var('max_days_rest') }})            as f_home_days_rest,
    least(a.days_rest, {{ var('max_days_rest') }})            as f_away_days_rest,
    h.points_l5 - a.points_l5                                 as f_diff_points_l5,
    (h.goals_for_l5 - h.goals_against_l5)
        - (a.goals_for_l5 - a.goals_against_l5)               as f_diff_goal_diff_l5,
    h.shots_on_target_for_l5 - a.shots_on_target_for_l5       as f_diff_shots_on_target_l5

from matches m
join form h on h.match_id = m.match_id and h.team_id = m.home_team_id
join form a on a.match_id = m.match_id and a.team_id = m.away_team_id
left join elo e on e.match_id = m.match_id
