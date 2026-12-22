"""SparkSession factory. Local mode by default; on EMR/Databricks the session already exists."""

from __future__ import annotations

import os

from pyspark.sql import SparkSession


def get_spark(app_name: str = "football-prediction") -> SparkSession:
    return (
        SparkSession.builder.appName(app_name)
        .master(os.getenv("SPARK_MASTER", "local[*]"))
        .config("spark.driver.memory", os.getenv("SPARK_DRIVER_MEMORY", "2g"))
        .config("spark.sql.session.timeZone", "UTC")
        # Only overwrite the season partitions we rewrite (incremental loads)
        .config("spark.sql.sources.partitionOverwriteMode", "dynamic")
        .config("spark.sql.shuffle.partitions", "8")
        .config("spark.ui.showConsoleProgress", "false")
        .getOrCreate()
    )
