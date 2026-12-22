# Observability

Four questions, four layers of signals.

## 1. Did the pipeline run? (orchestration)

- Airflow retries with exponential backoff on transient failures (network, source down).
- Data-quality tasks have `retries=0`: a broken file won't fix itself.
- `on_failure_callback` logs every failure and posts to Slack/Teams when `ALERT_WEBHOOK_URL` is set.
- SLA on `predict_next_round`; `dagrun_timeout` stops hung runs.
- Scheduler and webserver health checks in `docker-compose.yml`.

## 2. Is the data fresh and well-formed? (data)

| Check | Where | Fails when |
|---|---|---|
| Schema drift | `fp check` (bronze) | a required column disappears from a season file |
| Freshness | `fp check` (bronze) | in-season, latest result is older than `max_staleness_days` |
| Unknown teams | PySpark silver | a team name isn't in `config/team_name_map.csv` (e.g. new promoted team) |
| Invalid rows | PySpark silver | unparseable dates or results outside H/D/A |
| Integrity | dbt tests | duplicate ids, nulls, broken relationships |
| Leakage | dbt singular tests | a rolling window includes the current match |
| Volume | bronze manifest | row counts per season (≈380 for a full season) |

## 3. Is the model still good? (ML)

Every training run writes `ml/metrics/metrics_<timestamp>.json` and `latest.json` with
log loss, Brier, RPS and accuracy for each model, **next to the bookmaker benchmark and a naive
baseline**. Tracking these files over time shows model drift. A simple rule to automate next:
alert if the model's RPS gets worse than the naive baseline, or drifts far from the bookmakers.

## 4. What does it cost? (cloud)

- AWS Budget per environment with alerts at 80% (actual) and 100% (forecast).
- Athena workgroup with a per-query scan limit.
- S3 lifecycle rules (old versions expire, bronze moves to Infrequent Access).

## Next steps

- [Elementary](https://www.elementary-data.com/) for dbt test history and anomaly detection.
- OpenLineage integration in Airflow for automatic lineage.
- CloudWatch dashboards when running on ECS / EMR Serverless.
