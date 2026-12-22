"""Configuration: settings file, environment variables and season helpers."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
OUTCOMES = ["H", "D", "A"]  # fixed class order used everywhere (home win, draw, away win)


@dataclass(frozen=True)
class Paths:
    lake: Path
    ml: Path
    config_dir: Path

    @property
    def bronze(self) -> Path:
        return self.lake / "bronze"

    @property
    def silver(self) -> Path:
        return self.lake / "silver"

    @property
    def gold(self) -> Path:
        return self.lake / "gold"


def get_env() -> str:
    env = os.getenv("FP_ENV", "dev").lower()
    if env not in {"dev", "qa", "prd"}:
        raise ValueError(f"FP_ENV must be dev, qa or prd (got {env!r})")
    return env


def get_paths() -> Paths:
    config_dir = Path(os.getenv("FP_CONFIG_DIR", REPO_ROOT / "config"))
    lake = Path(os.getenv("LAKE_PATH", REPO_ROOT / "data" / "lake"))
    ml = Path(os.getenv("ML_PATH", REPO_ROOT / "data" / "ml"))
    return Paths(lake=lake, ml=ml, config_dir=config_dir)


@lru_cache(maxsize=1)
def load_settings() -> dict:
    with open(get_paths().config_dir / "settings.yml", encoding="utf-8") as f:
        return yaml.safe_load(f)


# --- Seasons -------------------------------------------------------------------------------
# football-data.co.uk identifies a season by a 4-digit code: 2014/15 -> "1415".


def season_code(start_year: int) -> str:
    return f"{start_year % 100:02d}{(start_year + 1) % 100:02d}"


def season_start_year(code: str) -> int:
    """'1415' -> 2014 (valid for seasons 2000/01 onwards)."""
    return 2000 + int(code[:2])


def current_season_start_year(today: date | None = None) -> int:
    """Premier League seasons start in August."""
    today = today or date.today()
    return today.year if today.month >= 8 else today.year - 1


def all_season_codes(first_start_year: int, today: date | None = None) -> list[str]:
    last = current_season_start_year(today)
    return [season_code(y) for y in range(first_start_year, last + 1)]


def is_off_season(today: date | None = None) -> bool:
    """June and July have no Premier League matches."""
    today = today or date.today()
    return today.month in (6, 7)
