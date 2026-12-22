-- Elo ratings before kick-off of each match
select
    match_id,
    home_elo_pre,
    away_elo_pre,
    home_elo_expected
from {{ read_lake('silver/elo_match/elo_match.parquet') }}
