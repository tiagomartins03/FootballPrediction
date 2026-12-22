"""Shared settings for the FootballPrediction DAGs."""

from __future__ import annotations

import json
import logging
import os
import urllib.request
from datetime import timedelta

log = logging.getLogger(__name__)

FP_ENV = os.getenv("FP_ENV", "dev")
DBT_DIR = os.getenv("DBT_PROJECT_DIR", "/opt/airflow/dbt")

# Every task shells out to the project's own virtualenv via the `fp` / `dbt` wrappers,
# so Airflow's dependencies and the project's never conflict.
TASK_ENV = {
    "FP_ENV": FP_ENV,
    "LAKE_PATH": os.getenv("LAKE_PATH", "/opt/airflow/data/lake"),
    "ML_PATH": os.getenv("ML_PATH", "/opt/airflow/data/ml"),
    "FP_CONFIG_DIR": os.getenv("FP_CONFIG_DIR", "/opt/airflow/fp_config"),
    "PYTHONPATH": "/opt/airflow/src",
    "JAVA_HOME": os.getenv("JAVA_HOME", "/usr/lib/jvm/default-java"),
    "DBT_PROFILES_DIR": DBT_DIR,
    "SPARK_DRIVER_MEMORY": os.getenv("SPARK_DRIVER_MEMORY", "2g"),
    "PATH": "/usr/local/bin:/usr/bin:/bin",
    "HOME": "/home/airflow",
}


def notify_failure(context) -> None:
    """Failure callback: always logs, and posts to a Slack/Teams webhook if configured."""
    ti = context["task_instance"]
    message = (
        f":red_circle: [{FP_ENV}] {ti.dag_id}.{ti.task_id} failed "
        f"(run {context['run_id']}, try {ti.try_number}). Log: {ti.log_url}"
    )
    log.error(message)
    url = os.getenv("ALERT_WEBHOOK_URL")
    if not url:
        return
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps({"text": message}).encode(),
            headers={"Content-Type": "application/json"},
        )
        urllib.request.urlopen(req, timeout=10)
    except Exception as exc:  # alerts must never break the pipeline
        log.warning("Could not send alert: %s", exc)


DEFAULT_ARGS = {
    "owner": "data-engineering",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "retry_exponential_backoff": True,
    "on_failure_callback": notify_failure,
}
