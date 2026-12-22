{{ config(location=gold_location('fct_fixture_features')) }}

-- GOLD: one row per UPCOMING fixture with the same f_ features as fct_match_features,
-- built from each team's current form and Elo. Consumed by fp.ml.predict.
with fixtures as (
    select * from {{ ref('stg_fixtures') }}
),
played as (
    select home_team_id, away_team_id, match_date from {{ ref('stg_matches') }}
),
form as (
    select * from {{ ref('int_team_current_form') }}
),
elo as (
    select * from {{ ref('stg_elo_current') }}
)

select
    f.match_date,
    f.kickoff_time,
    f.home_team_id,
    f.away_team_id,
    f.home_team_name,
    f.away_team_name,
    f.odds_home,
    f.odds_draw,
    f.odds_away,
    {{ implied_prob('odds_home', 'f') }} as book_p_home,
    {{ implied_prob('odds_draw', 'f') }} as book_p_draw,
    {{ implied_prob('odds_away', 'f') }} as book_p_away,

    eh.elo                                   as f_home_elo,
    ea.elo                                   as f_away_elo,
    eh.elo - ea.elo                          as f_elo_diff,
    {{ elo_expected('eh.elo', 'ea.elo') }}   as f_elo_home_expected,

    {{ form_features('h', 'home') }},
    {{ form_features('a', 'away') }},

    h.home_venue_points_l5                                                    as f_home_venue_points_l5,
    a.away_venue_points_l5                                                    as f_away_venue_points_l5,
    least(date_diff('day', h.last_match_date, f.match_date), {{ var('max_days_rest') }}) as f_home_days_rest,
    least(date_diff('day', a.last_match_date, f.match_date), {{ var('max_days_rest') }}) as f_away_days_rest,
    h.points_l5 - a.points_l5                                                 as f_diff_points_l5,
    (h.goals_for_l5 - h.goals_against_l5) - (a.goals_for_l5 - a.goals_against_l5) as f_diff_goal_diff_l5,
    h.shots_on_target_for_l5 - a.shots_on_target_for_l5                       as f_diff_shots_on_target_l5

from fixtures f
left join form h on h.team_id = f.home_team_id
left join form a on a.team_id = f.away_team_id
left join elo eh on eh.team_id = f.home_team_id
left join elo ea on ea.team_id = f.away_team_id
-- drop fixtures that have already been played (the fixtures file can lag behind results)
where not exists (
    select 1 from played p
    where p.home_team_id = f.home_team_id
      and p.away_team_id = f.away_team_id
      and p.match_date = f.match_date
)
