from datetime import date

from fp.config import (
    all_season_codes,
    current_season_start_year,
    is_off_season,
    season_code,
    season_start_year,
)


def test_season_code_roundtrip():
    assert season_code(2014) == "1415"
    assert season_code(2099) == "9900"
    assert season_start_year("2526") == 2025


def test_current_season_switches_in_august():
    assert current_season_start_year(date(2026, 7, 31)) == 2025
    assert current_season_start_year(date(2026, 8, 1)) == 2026


def test_all_season_codes():
    assert all_season_codes(2023, date(2025, 9, 1)) == ["2324", "2425", "2526"]


def test_off_season():
    assert is_off_season(date(2026, 6, 15))
    assert not is_off_season(date(2026, 12, 19))
