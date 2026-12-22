-- Played matches cannot be in the future (catches date parsing errors such as dd/mm vs mm/dd)
select match_id, match_date
from {{ ref('stg_matches') }}
where match_date > current_date
