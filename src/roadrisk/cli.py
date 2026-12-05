"""Command line entry point."""

import argparse
import json
import logging
import time
from collections import defaultdict
from pathlib import Path

import httpx

from roadrisk.bronze.load import load_bronze
from roadrisk.config.settings import Settings
from roadrisk.ingestion.download import sync
from roadrisk.ingestion.mirror import import_drop
from roadrisk.spark import build_spark


def main() -> None:
    parser = argparse.ArgumentParser(prog="roadrisk")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("download", help="fetch new or revised files from data.gouv.fr")
    mirror = commands.add_parser("import-drop", help="fill landing from a data-drop checkout")
    mirror.add_argument("directory", type=Path)
    commands.add_parser("bronze", help="load landed files that bronze does not hold yet")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("py4j").setLevel(logging.WARNING)
    settings = Settings()

    if args.command == "download":
        with httpx.Client(timeout=settings.http_timeout_seconds, follow_redirects=True) as client:
            print(f"{len(sync(settings, client))} new file(s)")
    elif args.command == "import-drop":
        print(f"{len(import_drop(args.directory, Path(settings.landing_dir)))} new file(s)")
    else:
        started = time.monotonic()
        results = load_bronze(build_spark(settings), settings)
        totals: dict[str, int] = defaultdict(int)
        for batch, rows in results.items():
            totals[batch.split("-")[0]] += rows
        print(
            json.dumps(
                {
                    "files": len(results),
                    "rows_written": totals,
                    "seconds": round(time.monotonic() - started, 1),
                }
            )
        )
