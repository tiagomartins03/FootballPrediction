"""Synthetic data in the exact football-data.co.uk CSV format.

Used by CI (end-to-end test without internet) and to try the pipeline offline:

    fp sample-data --seasons 6

Writes bronze/results/season=XXXX/E0.csv and bronze/fixtures/fixtures.csv.
"""

from __future__ import annotations

import csv
import logging
from datetime import date, timedelta

import numpy as np

from fp.config import current_season_start_year, get_paths, season_code

log = logging.getLogger(__name__)

TEAMS = [
    "Arsenal",
    "Aston Villa",
    "Bournemouth",
    "Brentford",
    "Brighton",
    "Burnley",
    "Chelsea",
    "Crystal Palace",
    "Everton",
    "Fulham",
    "Leeds",
    "Leicester",
    "Liverpool",
    "Man City",
    "Man United",
    "Newcastle",
    "Nott'm Forest",
    "Southampton",
    "Tottenham",
    "West Ham",
    "Wolves",
    "Sunderland",
    "Ipswich",
]
HEADER = [
    "Div",
    "Date",
    "Time",
    "HomeTeam",
    "AwayTeam",
    "FTHG",
    "FTAG",
    "FTR",
    "HTHG",
    "HTAG",
    "HTR",
    "Referee",
    "HS",
    "AS",
    "HST",
    "AST",
    "HF",
    "AF",
    "HC",
    "AC",
    "HY",
    "AY",
    "HR",
    "AR",
    "B365H",
    "B365D",
    "B365A",
]


def _odds(p: np.ndarray, margin: float = 0.05) -> list[float]:
    return [round(1.0 / (x * (1 + margin)), 2) for x in p]


def _match_probs(lam_h: float, lam_a: float) -> np.ndarray:
    from fp.ml.models import outcome_probs_from_goals

    return outcome_probs_from_goals(np.array([lam_h]), np.array([lam_a]))[0]


def generate(n_seasons: int = 6, seed: int = 7) -> None:
    rng = np.random.default_rng(seed)
    bronze = get_paths().bronze
    strength = {t: rng.normal(0, 0.35) for t in TEAMS}
    last_start = current_season_start_year() - 1  # only finished seasons
    league = TEAMS[:20]
    pool = TEAMS[20:]  # teams outside the league (Championship)

    for start in range(last_start - n_seasons + 1, last_start + 1):
        code = season_code(start)
        if start != last_start - n_seasons + 1:  # promotion / relegation: swap 3 teams
            table = sorted(league, key=lambda t: strength[t])
            relegated = table[:3]
            promoted = pool[:3]
            league = [t for t in league if t not in relegated] + promoted
            pool = pool[3:] + relegated
        for t in league:  # strengths drift between seasons
            strength[t] += rng.normal(0, 0.1)

        fixtures = [(h, a) for h in league for a in league if h != a]
        rng.shuffle(fixtures)
        first_day = date(start, 8, 10)
        rows = []
        for i, (h, a) in enumerate(fixtures):
            d = first_day + timedelta(days=7 * (i // 10) + int(rng.integers(0, 3)))
            lam_h = float(np.exp(0.25 + strength[h] - strength[a]))
            lam_a = float(np.exp(0.0 + strength[a] - strength[h]))
            hg, ag = int(rng.poisson(lam_h)), int(rng.poisson(lam_a))
            hthg, htag = int(rng.binomial(hg, 0.45)), int(rng.binomial(ag, 0.45))
            res = "H" if hg > ag else "A" if ag > hg else "D"
            htr = "H" if hthg > htag else "A" if htag > hthg else "D"
            hs, as_ = int(rng.poisson(8 + 4 * lam_h)), int(rng.poisson(8 + 4 * lam_a))
            hst, ast = int(rng.binomial(hs, 0.35)), int(rng.binomial(as_, 0.35))
            # older seasons use 2-digit years, like the real files
            date_str = d.strftime("%d/%m/%y") if start < 2018 else d.strftime("%d/%m/%Y")
            rows.append(
                (
                    d,
                    [
                        "E0",
                        date_str,
                        "15:00",
                        h,
                        a,
                        hg,
                        ag,
                        res,
                        hthg,
                        htag,
                        htr,
                        "M Dean",
                        hs,
                        as_,
                        max(hst, hg),
                        max(ast, ag),
                        int(rng.poisson(11)),
                        int(rng.poisson(11)),
                        int(rng.poisson(5.5)),
                        int(rng.poisson(4.5)),
                        int(rng.poisson(1.7)),
                        int(rng.poisson(1.9)),
                        int(rng.binomial(1, 0.05)),
                        int(rng.binomial(1, 0.06)),
                        *_odds(_match_probs(lam_h, lam_a)),
                    ],
                )
            )
        rows = [r for _, r in sorted(rows, key=lambda x: x[0])]
        out = bronze / "results" / f"season={code}"
        out.mkdir(parents=True, exist_ok=True)
        with open(out / "E0.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(HEADER)
            w.writerows(rows)
        log.info("Synthetic season %s: %d matches", code, len(rows))

    # Upcoming round
    upcoming = date.today() + timedelta(days=5)
    teams = league.copy()
    rng.shuffle(teams)
    out = bronze / "fixtures"
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "fixtures.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Div", "Date", "Time", "HomeTeam", "AwayTeam", "B365H", "B365D", "B365A"])
        for h, a in zip(teams[0::2], teams[1::2], strict=True):
            lam_h = float(np.exp(0.25 + strength[h] - strength[a]))
            lam_a = float(np.exp(strength[a] - strength[h]))
            w.writerow(
                [
                    "E0",
                    upcoming.strftime("%d/%m/%Y"),
                    "15:00",
                    h,
                    a,
                    *_odds(_match_probs(lam_h, lam_a)),
                ]
            )
    log.info("Synthetic fixtures written for %s", upcoming)
