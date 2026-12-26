"""Track supply chain disruptions.

    python -m tracker run --report reports/latest.md
    python -m tracker schedule --minutes 60
"""
import argparse
import logging
import os
import sys
import time
from pathlib import Path

import psycopg

from tracker.extract import make_session
from tracker.load import create_schema, load_routes
from tracker.pipeline import run_pipeline
from tracker.report import build_report


def run_once(database_url: str, report_path: str | None) -> bool:
    """Run the pipeline once, then print the report and optionally save it."""
    with psycopg.connect(database_url) as conn, make_session() as session:
        create_schema(conn)
        load_routes(conn)
        ok = run_pipeline(conn, session)
        report = build_report(conn)
    print(report)
    if report_path:
        Path(report_path).write_text(report, encoding="utf-8")
    return ok


def main(argv=None) -> int:
    """Return 0 on success, 1 if a source failed, 2 if setup is missing."""
    parser = argparse.ArgumentParser(prog="tracker", description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name, text in [("run", "run once"), ("schedule", "run again and again")]:
        command = commands.add_parser(name, help=text)
        command.add_argument("--report", help="also save the report to this file")
        if name == "schedule":
            command.add_argument("--minutes", type=int, default=60)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        print("Error: set DATABASE_URL first (see README)", file=sys.stderr)
        return 2

    if args.command == "run":
        return 0 if run_once(database_url, args.report) else 1

    while True:
        try:
            run_once(database_url, args.report)
        except psycopg.OperationalError:
            logging.exception("Database not reachable, trying again next time")
        time.sleep(args.minutes * 60)


if __name__ == "__main__":
    sys.exit(main())
