# Data governance

How the project answers the usual governance questions: *what data do we have, where did it
come from, who owns it, can we use it, and can we trust it?*

## Catalog and ownership

| Asset | Owner | Catalog | Classification |
|---|---|---|---|
| bronze/results, bronze/fixtures | data-engineering | lake manifests (`_manifest.json`) | public sports data |
| silver/matches, silver/fixtures, silver/elo_* | data-engineering | dbt docs (staging models) + Glue (cloud) | public sports data |
| gold/fct_match_features, gold/fct_fixture_features | data-engineering | dbt docs (`meta`: owner, consumers, SLA) + Glue | public sports data |
| ml/models, ml/metrics, ml/predictions | data-science | versioned files with timestamps | derived |

- Locally, `dbt docs generate && dbt docs serve` publishes descriptions, owners, tests and
  **column-level lineage** from source to gold.
- In AWS, each environment has its own Glue database (`fp_dev`, `fp_qa`, `fp_prd`) tagged with
  owner, classification and `contains_pii`.

## Lineage

```
football-data.co.uk ──► bronze (raw CSV + manifest: url, sha256, rows, ingested_at)
                    ──► silver (PySpark: typed, canonical team ids, match_id)
                    ──► silver Elo (pandas)
                    ──► gold (dbt: features)  ──► models ──► predictions
```

Every bronze file records its source URL, SHA-256 and ingestion time, so any number in gold can
be traced back to the exact file it came from.

## Personal data (LGPD / GDPR)

The current sources contain **no personal data** apart from referee names (public, professional
information). When player-level data is added (FPL API, market values):

- player data stays at the professional level (performance, minutes, market value);
- no dates of birth, nationality or contract salaries in gold unless a model needs them;
- columns are tagged `contains_pii: true` in dbt `meta` and masked in non-prd environments.

## Licences

Raw data is **not committed** to Git (`data/` is in `.gitignore`). Each source's terms are
recorded in dbt `meta.licence`. Check them before publishing data or a public dashboard.

## Quality as a contract

Downstream consumers can rely on:

- `match_id` unique and not null; `result` ∈ {H, D, A}; team ids exist in the reference table;
- no features computed with information from the match itself (anti-leakage tests);
- no played matches dated in the future (catches date-format errors);
- bookmaker implied probabilities summing to 1.

A failed test stops the Airflow DAG before training, so a broken table never reaches the model.

## Access control (cloud)

- One IAM role per environment for the pipeline, scoped to that environment's bucket, Glue
  database and Athena workgroup.
- GitHub Actions uses OIDC: no long-lived AWS keys; each GitHub environment can only assume
  its own role.
- Production buckets cannot be force-destroyed by Terraform.
