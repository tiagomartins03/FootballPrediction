-- Bookmaker implied probabilities (margin removed) must sum to 1 when odds exist
select match_id, book_p_home + book_p_draw + book_p_away as total
from {{ ref('fct_match_features') }}
where odds_home is not null
  and abs(book_p_home + book_p_draw + book_p_away - 1.0) > 1e-6
