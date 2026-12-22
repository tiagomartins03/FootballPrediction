"""Pre-transformation checks on the bronze layer: schema drift and freshness.

These run as an Airflow task between ingestion and Spark, so a broken or stale source
stops the pipeline *before* bad data reaches silver/gold.
"""

from __future__ import annotations

import csv
import io
import logging
from datetime import date, datetime, timedelta

from fp.config import (
    current_season_start_year,
    get_paths,
    is_off_season,
    load_settings,
    season_code,
)

log = logging.getLogger(__name__)


class DataQualityError(RuntimeError):
    pass


def _parse_date(value: str) -> date:
    for fmt in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Unrecognised date: {value!r}")


def _read_rows(path) -> tuple[list[str], list[dict]]:
    text = path.read_bytes().decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    rows = [r for r in reader if (r.get("HomeTeam") or "").strip()]
    return reader.fieldnames or [], rows


def check_schema() -> None:
    """Every season file must contain the required columns."""
    required = set(load_settings()["quality"]["required_columns"])
    problems = []
    for path in sorted((get_paths().bronze / "results").glob("season=*/*.csv")):
        header, rows = _read_rows(path)
        missing = required - set(header)
        if missing:
            problems.append(f"{path}: missing columns {sorted(missing)}")
        if not rows:
            problems.append(f"{path}: no data rows")
    if problems:
        raise DataQualityError("Schema check failed:\n" + "\n".join(problems))
    log.info("Schema check passed")


def check_freshness(today: date | None = None) -> None:
    """In-season, the latest result must be recent."""
    today = today or date.today()
    if is_off_season(today):
        log.info("Off-season: freshness check skipped")
        return

    max_days = load_settings()["quality"]["max_staleness_days"]
    code = season_code(current_season_start_year(today))
    path = get_paths().bronze / "results" / f"season={code}" / f"{load_settings()['source']['league_code']}.csv"
    if not path.exists():
        # Early August, before the first round, the file may legitimately not exist yet
        if today.month == 8:
            log.warning("Current season file not available yet: %s", path)
            return
        raise DataQualityError(f"Current season file missing: {path}")

    _, rows = _read_rows(path)
    latest = max(_parse_date(r["Date"]) for r in rows)
    if today - latest > timedelta(days=max_days):
        raise DataQualityError(f"Stale data: latest match is {latest}, more than {max_days} days before {today}")
    log.info("Freshness check passed (latest match %s)", latest)


def run_all() -> None:
    check_schema()
    check_freshness()
