"""Inspect, verify, back up, and restore the local calculation store."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from primespace.calculations import CalculationService, default_store_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--store",
        type=Path,
        default=default_store_path(),
        help="calculation store path",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("stats", help="show store and cache statistics")
    inspect_parser = commands.add_parser("inspect", help="show one calculation record")
    inspect_parser.add_argument("key", help="versioned calculation key")
    attempts_parser = commands.add_parser(
        "attempts", help="show failed or incomplete attempts for one key"
    )
    attempts_parser.add_argument("key", help="versioned calculation key")
    commands.add_parser("verify", help="verify SQLite and record integrity")
    backup_parser = commands.add_parser("backup", help="create a SQLite backup")
    backup_parser.add_argument("destination", type=Path)
    export_parser = commands.add_parser("export-jsonl", help="export records as JSONL")
    export_parser.add_argument("destination", type=Path)
    import_parser = commands.add_parser("import-jsonl", help="import validated JSONL records")
    import_parser.add_argument("source", type=Path)
    commands.add_parser("rebuild-cache", help="rebuild indexes and recent memory cache")
    arguments = parser.parse_args()

    with CalculationService(arguments.store) as service:
        if arguments.command == "stats":
            print(json.dumps(asdict(service.stats()), indent=2))
        elif arguments.command == "inspect":
            record = service.store.lookup(arguments.key)
            if record is None:
                print(f"No calculation record found for {arguments.key}", file=sys.stderr)
                raise SystemExit(1)
            print(json.dumps(record.export_dict(), indent=2, ensure_ascii=False))
        elif arguments.command == "attempts":
            attempts = service.store.attempts_for(arguments.key)
            print(json.dumps([asdict(attempt) for attempt in attempts], indent=2))
        elif arguments.command == "verify":
            report = service.store.verify()
            print(
                json.dumps(
                    {**asdict(report), "valid": report.valid},
                    indent=2,
                )
            )
            if not report.valid:
                raise SystemExit(1)
        elif arguments.command == "backup":
            print(service.store.backup(arguments.destination))
        elif arguments.command == "export-jsonl":
            print(service.store.export_jsonl(arguments.destination))
        elif arguments.command == "import-jsonl":
            inserted, existing = service.store.import_jsonl(arguments.source)
            print(f"Inserted {inserted:,}; already present {existing:,}.")
        elif arguments.command == "rebuild-cache":
            rebuilt = service.rebuild_cache()
            print(f"Cache rebuild {service.stats().cache_rebuild_status}; loaded {rebuilt:,} records.")


if __name__ == "__main__":
    main()
