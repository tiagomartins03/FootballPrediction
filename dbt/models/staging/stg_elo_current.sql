-- Latest Elo rating per team (after the most recent match)
select
    team_id,
    elo
from {{ read_lake('silver/elo_current/elo_current.parquet') }}
