-- Canonical team reference (also used by the PySpark mapping step)
select distinct
    team_id,
    team_name
from read_csv('{{ var("config_dir") }}/team_name_map.csv', header = true)
