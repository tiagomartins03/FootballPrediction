{#-
  Emits the rolling-form feature columns for one side of a match.
  All model features use the prefix "f_" - the ML code selects columns by that prefix,
  so adding a metric to `form_metrics` in dbt_project.yml automatically adds a feature.
-#}
{% macro form_features(alias, side) -%}
    {{ alias }}.prior_matches as f_{{ side }}_prior_matches,
    {%- for w in var('form_windows') %}
    {%- for m in var('form_metrics') %}
    {{ alias }}.{{ m }}_l{{ w }} as f_{{ side }}_{{ m }}_l{{ w }}{{ "," if not loop.last }}
    {%- endfor %}{{ "," if not loop.last }}
    {%- endfor %}
{%- endmacro %}

{#- Implied probabilities from decimal odds with the bookmaker margin removed -#}
{% macro implied_prob(odds_col, alias='') -%}
    {%- set p = alias ~ '.' if alias else '' -%}
    (1.0 / {{ p }}{{ odds_col }}) / (1.0 / {{ p }}odds_home + 1.0 / {{ p }}odds_draw + 1.0 / {{ p }}odds_away)
{%- endmacro %}

{#- Expected home score from Elo ratings (must match fp.ml.elo.expected_home_score) -#}
{% macro elo_expected(home_elo, away_elo) -%}
    1.0 / (1.0 + power(10, ({{ away_elo }} - ({{ home_elo }} + {{ var('elo_home_advantage') }})) / 400.0))
{%- endmacro %}
