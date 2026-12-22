"""Weekly pipeline: refresh the current season, rebuild features, retrain, predict next round.

ingest -> quality checks -> spark silver -> elo -> dbt build (gold + tests) -> train -> predict
"""

from __future__ import annotations

from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator
from common import DBT_DIR, DEFAULT_ARGS, FP_ENV, TASK_ENV

with DAG(
    dag_id="premier_league_weekly",
    description="Weekly Premier League refresh, retrain and prediction",
    start_date=datetime(2026, 8, 1),
    schedule="0 6 * * 2",  # Tuesdays 06:00 UTC: after the weekend + Monday games
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULT_ARGS,
    dagrun_timeout=timedelta(hours=1),
    tags=["football", "weekly", FP_ENV],
    doc_md=__doc__,
) as dag:
    ingest = BashOperator(
        task_id="ingest_current_season",
        bash_command="fp ingest",
        env=TASK_ENV,
        execution_timeout=timedelta(minutes=10),
    )

    quality = BashOperator(
        task_id="quality_checks",
        bash_command="fp check",
        env=TASK_ENV,
        retries=0,  # a failed check is a data problem, retrying won't fix it
    )

    silver = BashOperator(
        task_id="spark_bronze_to_silver",
        bash_command="fp silver",
        env=TASK_ENV,
        execution_timeout=timedelta(minutes=20),
    )

    elo = BashOperator(task_id="compute_elo", bash_command="fp elo", env=TASK_ENV)

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"cd {DBT_DIR} && dbt build --target {FP_ENV}",
        env=TASK_ENV,
        retries=0,
    )

    train = BashOperator(
        task_id="train_and_evaluate",
        bash_command="fp train",
        env=TASK_ENV,
        execution_timeout=timedelta(minutes=20),
    )

    predict = BashOperator(
        task_id="predict_next_round",
        bash_command="fp predict",
        env=TASK_ENV,
        sla=timedelta(hours=1),
    )

    ingest >> quality >> silver >> elo >> dbt_build >> train >> predict
