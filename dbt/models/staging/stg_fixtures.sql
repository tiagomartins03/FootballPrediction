-- Upcoming Premier League fixtures (with pre-match odds when published)
select
    cast(match_date as date) as match_date,
    kickoff_time,
    home_team_id,
    away_team_id,
    home_team_name,
    away_team_name,
    odds_home,
    odds_draw,
    odds_away
from {{ read_lake('silver/fixtures/*.parquet') }}
