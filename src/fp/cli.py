"""Command-line entry point used by Airflow tasks and for manual runs.

fp ingest [--all-seasons] [--seasons 2425 2526] [--no-fixtures]
fp check [--schema-only]
fp sample-data [--seasons 6]
fp silver [--seasons 2526]
fp elo
fp train
fp predict
fp export-frontend
"""

from __future__ import annotations

import argparse
import logging
import sys


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")
    parser = argparse.ArgumentParser(prog="fp")
    sub = parser.add_subparsers(dest="command", required=True)

    p_ing = sub.add_parser("ingest", help="download source files into bronze")
    p_ing.add_argument("--all-seasons", action="store_true")
    p_ing.add_argument("--seasons", nargs="*")
    p_ing.add_argument("--no-fixtures", action="store_true")

    p_chk = sub.add_parser("check", help="schema + freshness checks on bronze")
    p_chk.add_argument("--schema-only", action="store_true", help="skip the freshness check")

    p_sil = sub.add_parser("silver", help="PySpark bronze -> silver")
    p_sil.add_argument("--seasons", nargs="*")

    p_smp = sub.add_parser("sample-data", help="write synthetic bronze data (offline / CI)")
    p_smp.add_argument("--seasons", type=int, default=6)

    sub.add_parser("elo", help="compute Elo ratings")
    sub.add_parser("train", help="train and evaluate models")
    sub.add_parser("predict", help="predict upcoming fixtures")
    sub.add_parser("export-frontend", help="backtest + upcoming predictions as JSON for frontend/")

    args = parser.parse_args(argv)

    if args.command == "ingest":
        from fp.ingestion.football_data import ingest_fixtures, ingest_results, seasons_to_ingest

        seasons = args.seasons or seasons_to_ingest(args.all_seasons)
        changed = ingest_results(seasons)
        logging.info("Seasons changed: %s", changed or "none")
        if not args.no_fixtures:
            ingest_fixtures()
    elif args.command == "check":
        from fp.quality.checks import check_freshness, check_schema

        check_schema()
        if not args.schema_only:
            check_freshness()
    elif args.command == "silver":
        from fp.spark.bronze_to_silver import run

        run(args.seasons)
    elif args.command == "sample-data":
        from fp.sample_data import generate

        generate(args.seasons)
    elif args.command == "elo":
        from fp.ml.elo import run

        run()
    elif args.command == "train":
        from fp.ml.train import run

        run()
    elif args.command == "predict":
        from fp.ml.predict import run

        run()
    elif args.command == "export-frontend":
        from fp.export_frontend import run

        run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
