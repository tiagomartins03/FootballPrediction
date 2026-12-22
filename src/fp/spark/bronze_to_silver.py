"""Bronze (raw CSV) -> silver (typed, deduplicated parquet) with PySpark.

Responsibilities:
- read each season file (columns vary between seasons, so files are read one by one and
  combined with unionByName(allowMissingColumns=True));
- parse dates (football-data uses both dd/mm/yy and dd/mm/yyyy);
- rename to a stable snake_case schema and cast types;
- map source team names to canonical ids (fails loudly on unknown names);
- build a deterministic match_id and deduplicate;
- write parquet partitioned by season (dynamic overwrite = incremental per season).
"""

from __future__ import annotations

import logging
from pathlib import Path

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.window import Window

from fp.config import get_paths, load_settings
from fp.spark.session import get_spark

log = logging.getLogger(__name__)

# source column -> (silver column, type)
RESULT_COLUMNS: dict[str, tuple[str, str]] = {
    "Time": ("kickoff_time", "string"),
    "FTHG": ("home_goals", "int"),
    "FTAG": ("away_goals", "int"),
    "FTR": ("result", "string"),
    "HTHG": ("ht_home_goals", "int"),
    "HTAG": ("ht_away_goals", "int"),
    "Referee": ("referee", "string"),
    "HS": ("home_shots", "int"),
    "AS": ("away_shots", "int"),
    "HST": ("home_shots_on_target", "int"),
    "AST": ("away_shots_on_target", "int"),
    "HF": ("home_fouls", "int"),
    "AF": ("away_fouls", "int"),
    "HC": ("home_corners", "int"),
    "AC": ("away_corners", "int"),
    "HY": ("home_yellow", "int"),
    "AY": ("away_yellow", "int"),
    "HR": ("home_red", "int"),
    "AR": ("away_red", "int"),
    "B365H": ("odds_home", "double"),
    "B365D": ("odds_draw", "double"),
    "B365A": ("odds_away", "double"),
}

FIXTURE_COLUMNS: dict[str, tuple[str, str]] = {
    "Time": ("kickoff_time", "string"),
    "B365H": ("odds_home", "double"),
    "B365D": ("odds_draw", "double"),
    "B365A": ("odds_away", "double"),
}


def _parse_date(col: str) -> F.Column:
    c = F.trim(F.col(col))
    return F.when(F.length(c) == 8, F.to_date(c, "dd/MM/yy")).otherwise(F.to_date(c, "dd/MM/yyyy"))


def _read_csv(spark: SparkSession, path: Path) -> DataFrame:
    df = spark.read.option("header", True).option("encoding", "UTF-8").option("mode", "PERMISSIVE").csv(str(path))
    # strip a possible BOM / whitespace from header names
    return df.toDF(*[c.replace("\ufeff", "").strip() for c in df.columns])


def _select_typed(df: DataFrame, columns: dict[str, tuple[str, str]]) -> DataFrame:
    exprs = [
        _parse_date("Date").alias("match_date"),
        F.trim("HomeTeam").alias("home_source_name"),
        F.trim("AwayTeam").alias("away_source_name"),
    ]
    for src, (dst, dtype) in columns.items():
        if src in df.columns:
            exprs.append(F.col(src).cast(dtype).alias(dst))
        else:
            exprs.append(F.lit(None).cast(dtype).alias(dst))
    return df.where(F.trim(F.col("HomeTeam")) != "").select(*exprs)


def _team_map(spark: SparkSession) -> DataFrame:
    path = get_paths().config_dir / "team_name_map.csv"
    return F.broadcast(spark.read.option("header", True).csv(str(path)))


def _attach_teams(df: DataFrame, teams: DataFrame) -> DataFrame:
    home = teams.select(
        F.col("source_name").alias("home_source_name"),
        F.col("team_id").alias("home_team_id"),
        F.col("team_name").alias("home_team_name"),
    )
    away = teams.select(
        F.col("source_name").alias("away_source_name"),
        F.col("team_id").alias("away_team_id"),
        F.col("team_name").alias("away_team_name"),
    )
    out = df.join(home, "home_source_name", "left").join(away, "away_source_name", "left")

    unknown = (
        out.where(F.col("home_team_id").isNull())
        .select(F.col("home_source_name").alias("name"))
        .union(out.where(F.col("away_team_id").isNull()).select(F.col("away_source_name").alias("name")))
        .distinct()
        .collect()
    )
    if unknown:
        names = sorted(r["name"] for r in unknown)
        raise ValueError(f"Unmapped team names {names}. Add them to config/team_name_map.csv")
    return out.drop("home_source_name", "away_source_name")


def build_matches(spark: SparkSession, seasons: list[str] | None = None) -> DataFrame:
    bronze = get_paths().bronze / "results"
    season_dirs = sorted(bronze.glob("season=*"))
    if seasons:
        season_dirs = [d for d in season_dirs if d.name.split("=")[1] in seasons]
    if not season_dirs:
        raise FileNotFoundError(f"No bronze season folders found in {bronze}")

    frames = []
    for d in season_dirs:
        code = d.name.split("=")[1]
        for csv_path in d.glob("*.csv"):
            frames.append(_select_typed(_read_csv(spark, csv_path), RESULT_COLUMNS).withColumn("season", F.lit(code)))
    df = frames[0]
    for f in frames[1:]:
        df = df.unionByName(f, allowMissingColumns=True)

    df = _attach_teams(df, _team_map(spark))
    df = df.withColumn(
        "match_id",
        F.substring(
            F.sha2(F.concat_ws("|", "season", "match_date", "home_team_id", "away_team_id"), 256),
            1,
            16,
        ),
    ).withColumn("processed_at", F.current_timestamp())

    # Deduplicate (a corrected re-publication of the same match keeps one row)
    w = Window.partitionBy("match_id").orderBy(F.col("processed_at").desc())
    df = df.withColumn("_rn", F.row_number().over(w)).where("_rn = 1").drop("_rn")

    invalid = df.where(F.col("match_date").isNull() | ~F.col("result").isin("H", "D", "A")).count()
    if invalid:
        raise ValueError(f"{invalid} rows with invalid date or result")
    return df


def build_fixtures(spark: SparkSession) -> DataFrame | None:
    path = get_paths().bronze / "fixtures" / "fixtures.csv"
    if not path.exists():
        log.warning("No fixtures file at %s", path)
        return None
    league = load_settings()["source"]["league_code"]
    raw = _read_csv(spark, path)
    raw = raw.where(F.trim(F.col("Div")) == league)
    df = _select_typed(raw, FIXTURE_COLUMNS)
    df = _attach_teams(df, _team_map(spark))
    return df.withColumn("processed_at", F.current_timestamp())


def run(seasons: list[str] | None = None) -> None:
    spark = get_spark("bronze_to_silver")
    silver = get_paths().silver

    matches = build_matches(spark, seasons)
    (matches.repartition("season").write.mode("overwrite").partitionBy("season").parquet(str(silver / "matches")))
    log.info("silver/matches written (%d rows)", matches.count())

    fixtures = build_fixtures(spark)
    if fixtures is not None:
        fixtures.coalesce(1).write.mode("overwrite").parquet(str(silver / "fixtures"))
        log.info("silver/fixtures written (%d rows)", fixtures.count())
