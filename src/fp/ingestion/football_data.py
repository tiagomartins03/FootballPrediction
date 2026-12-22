"""Ingestion from football-data.co.uk into the bronze layer.

Bronze keeps the files exactly as downloaded (no parsing), plus a small manifest per file
with the ingestion timestamp, row count and SHA-256. Re-running is idempotent: if the
content hasn't changed, the file is not rewritten.

Layout:
    bronze/results/season=1415/E0.csv
    bronze/results/season=1415/_manifest.json
    bronze/fixtures/fixtures.csv
    bronze/fixtures/_manifest.json
"""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import UTC, datetime
from pathlib import Path

import requests

from fp.config import (
    all_season_codes,
    current_season_start_year,
    get_paths,
    load_settings,
    season_code,
)

log = logging.getLogger(__name__)


def _download(url: str) -> bytes:
    src = load_settings()["source"]
    resp = requests.get(
        url,
        timeout=src["request_timeout_seconds"],
        headers={"User-Agent": src["user_agent"]},
    )
    resp.raise_for_status()
    if not resp.content.strip():
        raise ValueError(f"Empty response from {url}")
    return resp.content


def _write_if_changed(content: bytes, target: Path, source_url: str) -> bool:
    """Write file + manifest. Returns True if the content changed."""
    target.parent.mkdir(parents=True, exist_ok=True)
    manifest_path = target.parent / "_manifest.json"
    sha = hashlib.sha256(content).hexdigest()

    if manifest_path.exists() and target.exists():
        previous = json.loads(manifest_path.read_text(encoding="utf-8"))
        if previous.get("sha256") == sha:
            log.info("Unchanged: %s", target)
            return False

    target.write_bytes(content)
    rows = max(content.count(b"\n") - 1, 0)  # minus header
    manifest = {
        "source_url": source_url,
        "file": target.name,
        "sha256": sha,
        "bytes": len(content),
        "rows": rows,
        "ingested_at": datetime.now(UTC).isoformat(),
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    log.info("Wrote %s (%d rows)", target, rows)
    return True


def ingest_results(season_codes: list[str]) -> list[str]:
    """Download season result files. Returns the seasons whose content changed."""
    src = load_settings()["source"]
    bronze = get_paths().bronze / "results"
    changed = []
    for code in season_codes:
        url = src["results_url"].format(season_code=code, league_code=src["league_code"])
        try:
            content = _download(url)
        except requests.HTTPError as exc:
            # The current season file may not exist yet in early August
            log.warning("Could not download %s: %s", url, exc)
            continue
        target = bronze / f"season={code}" / f"{src['league_code']}.csv"
        if _write_if_changed(content, target, url):
            changed.append(code)
    return changed


def ingest_fixtures() -> bool:
    src = load_settings()["source"]
    url = src["fixtures_url"]
    target = get_paths().bronze / "fixtures" / "fixtures.csv"
    return _write_if_changed(_download(url), target, url)


def seasons_to_ingest(all_seasons: bool) -> list[str]:
    settings = load_settings()["source"]
    if all_seasons:
        return all_season_codes(settings["first_season_start_year"])
    # Weekly run: only the current season changes
    return [season_code(current_season_start_year())]
