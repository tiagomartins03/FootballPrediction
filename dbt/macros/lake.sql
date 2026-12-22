{#- Read a parquet dataset from the lake, e.g. {{ read_lake('silver/matches/*/*.parquet', hive=true) }} -#}
{% macro read_lake(relative_path, hive=false) -%}
    read_parquet('{{ var("lake_path") }}/{{ relative_path }}'{% if hive %}, hive_partitioning = true{% endif %})
{%- endmacro %}

{#- Location of a gold (external) model in the lake -#}
{% macro gold_location(name) -%}
    {{ var("lake_path") }}/gold/{{ name }}.parquet
{%- endmacro %}
