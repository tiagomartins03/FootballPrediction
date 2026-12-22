"""Backfill: download every season since config.source.first_season_start_year and rebuild everything.

Trigger manually once after setup, or whenever the history needs to be rebuilt.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator
from common import DBT_DIR, DEFAULT_ARGS, FP_ENV, TASK_ENV

with DAG(
    dag_id="premier_league_backfill",
    description="Full history rebuild",
    start_date=datetime(2026, 1, 1),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULT_ARGS,
    tags=["football", "backfill", FP_ENV],
    doc_md=__doc__,
) as dag:
    ingest_all = BashOperator(
        task_id="ingest_all_seasons",
        bash_command="fp ingest --all-seasons",
        env=TASK_ENV,
        execution_timeout=timedelta(minutes=30),
    )
    schema_check = BashOperator(
        task_id="schema_check",
        bash_command="fp check --schema-only",
        env=TASK_ENV,
        retries=0,
    )
    silver_all = BashOperator(
        task_id="spark_bronze_to_silver_all",
        bash_command="fp silver",
        env=TASK_ENV,
        execution_timeout=timedelta(minutes=45),
    )
    elo = BashOperator(task_id="compute_elo", bash_command="fp elo", env=TASK_ENV)
    dbt_build = BashOperator(
        task_id="dbt_build_full_refresh",
        bash_command=f"cd {DBT_DIR} && dbt build --full-refresh --target {FP_ENV}",
        env=TASK_ENV,
        retries=0,
    )
    train = BashOperator(task_id="train_and_evaluate", bash_command="fp train", env=TASK_ENV)
    predict = BashOperator(task_id="predict_next_round", bash_command="fp predict", env=TASK_ENV)

    ingest_all >> schema_check >> silver_all >> elo >> dbt_build >> train >> predict
