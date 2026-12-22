-- One row per team per match ("long" format), from that team's point of view.
-- Makes rolling form a simple window over a single team column.
with matches as (
    select * from {{ ref('stg_matches') }}
),

home as (
    select
        match_id, season, match_date,
        home_team_id               as team_id,
        away_team_id               as opponent_id,
        true                       as is_home,
        home_goals                 as goals_for,
        away_goals                 as goals_against,
        home_shots                 as shots_for,
        away_shots                 as shots_against,
        home_shots_on_target       as shots_on_target_for,
        away_shots_on_target       as shots_on_target_against,
        home_corners               as corners_for,
        away_corners               as corners_against,
        home_fouls                 as fouls_committed,
        away_fouls                 as fouls_suffered,
        home_yellow                as yellow_cards,
        home_red                   as red_cards,
        case result when 'H' then 3 when 'D' then 1 else 0 end as points
    from matches
),

away as (
    select
        match_id, season, match_date,
        away_team_id               as team_id,
        home_team_id               as opponent_id,
        false                      as is_home,
        away_goals                 as goals_for,
        home_goals                 as goals_against,
        away_shots                 as shots_for,
        home_shots                 as shots_against,
        away_shots_on_target       as shots_on_target_for,
        home_shots_on_target       as shots_on_target_against,
        away_corners               as corners_for,
        home_corners               as corners_against,
        away_fouls                 as fouls_committed,
        home_fouls                 as fouls_suffered,
        away_yellow                as yellow_cards,
        away_red                   as red_cards,
        case result when 'A' then 3 when 'D' then 1 else 0 end as points
    from matches
)

select * from home
union all
select * from away
