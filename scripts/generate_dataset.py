"""Generate CSV integer datasets from the central descriptor registry."""

import argparse
import csv
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from primespace.calculations import (
    HASH_ALGORITHM,
    KEY_SCHEMA,
    KEY_SCHEMA_VERSION,
    RECORD_SCHEMA_VERSION,
    STORE_SCHEMA_VERSION,
    CalculationService,
    DescriptorRequest,
    default_store_path,
)
from primespace.descriptors import (
    DEFAULT_DESCRIPTOR_IDS,
    DescriptorRegistry,
    build_dataset_metadata,
    create_registry,
    metadata_path_for,
    write_dataset_metadata,
)

BASE_COLUMNS = ("n", "factorisation")
DEFAULT_BATCH_SIZE = 1000


def _csv_value(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    return value


def generate_dataset(
    output_path: Path,
    *,
    start: int = 1,
    end: int = 100,
    descriptor_ids: tuple[str, ...] | None = None,
    registry: DescriptorRegistry | None = None,
    parameter_overrides: dict[str, dict[str, object]] | None = None,
    calculation_service: CalculationService | None = None,
    store_path: Path | None = None,
    batch_size: int = DEFAULT_BATCH_SIZE,
) -> dict:
    """Generate an ordered CSV and metadata sidecar for a finite integer range."""
    if isinstance(start, bool) or not isinstance(start, int) or start < 1:
        raise ValueError("start must be a positive integer")
    if isinstance(end, bool) or not isinstance(end, int) or end < start:
        raise ValueError("end must be an integer greater than or equal to start")
    if isinstance(batch_size, bool) or not isinstance(batch_size, int) or batch_size < 1:
        raise ValueError("batch_size must be a positive integer")
    if calculation_service is not None and store_path is not None:
        raise ValueError("provide either calculation_service or store_path, not both")

    registry = registry or create_registry(PROJECT_ROOT / "extensions")
    selected_ids = DEFAULT_DESCRIPTOR_IDS if descriptor_ids is None else descriptor_ids
    descriptors = registry.select(list(selected_ids))
    parameter_overrides = parameter_overrides or {}
    unknown_parameter_descriptors = parameter_overrides.keys() - set(selected_ids)
    if unknown_parameter_descriptors:
        raise ValueError(
            "parameters supplied for unselected descriptors: "
            + ", ".join(sorted(unknown_parameter_descriptors))
        )
    selected_parameters: dict[str, dict[str, object]] = {}
    for descriptor in descriptors:
        overrides = parameter_overrides.get(descriptor.id, {})
        unknown = set(overrides) - descriptor.parameters.keys()
        if unknown:
            raise ValueError(
                f"unknown parameters for {descriptor.id}: {', '.join(sorted(unknown))}"
            )
        selected_parameters[descriptor.id] = dict(descriptor.parameters)
        selected_parameters[descriptor.id].update(overrides)

    columns = [*BASE_COLUMNS, *(descriptor.csv_column for descriptor in descriptors)]
    if len(columns) != len(set(columns)):
        raise ValueError("selected descriptors contain duplicate CSV columns")

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    owns_service = calculation_service is None
    service = calculation_service or CalculationService(store_path or default_store_path())
    try:
        with output_path.open("w", newline="", encoding="utf-8") as output_file:
            writer = csv.DictWriter(output_file, fieldnames=columns)
            writer.writeheader()
            for batch_start in range(start, end + 1, batch_size):
                integers = range(batch_start, min(end + 1, batch_start + batch_size))
                requests = tuple(
                    DescriptorRequest(
                        descriptor=descriptor,
                        n=n,
                        parameters=parameter_overrides.get(descriptor.id),
                        provenance={
                            "source": "dataset-generator",
                            "dataset": output_path.name,
                            "range": {"start": start, "end": end},
                        },
                    )
                    for n in integers
                    for descriptor in descriptors
                )
                outcomes = service.calculate_descriptors(requests)
                outcome_index = 0
                for n in integers:
                    factors = service.math_api.factorisation(n)
                    row = {
                        "n": n,
                        "factorisation": json.dumps(factors, separators=(",", ":")),
                    }
                    for descriptor in descriptors:
                        row[descriptor.csv_column] = _csv_value(
                            outcomes[outcome_index].value
                        )
                        outcome_index += 1
                    writer.writerow(row)
                service.math_api.clear_cache()
    finally:
        if owns_service:
            service.close()

    metadata = build_dataset_metadata(
        start,
        end,
        descriptors,
        selected_parameters,
        calculation_store={
            "format": "primespace-sqlite",
            "schema_version": STORE_SCHEMA_VERSION,
            "record_schema_version": RECORD_SCHEMA_VERSION,
            "key_schema": KEY_SCHEMA,
            "key_schema_version": KEY_SCHEMA_VERSION,
            "hash_algorithm": HASH_ALGORITHM,
        },
    )
    write_dataset_metadata(metadata_path_for(output_path), metadata)
    return metadata


def _parse_parameter(value: str) -> tuple[str, str, object]:
    try:
        setting, encoded_value = value.rsplit("=", 1)
        descriptor_id, name = setting.rsplit(".", 1)
        parameter_value = json.loads(encoded_value)
    except (ValueError, json.JSONDecodeError) as error:
        raise argparse.ArgumentTypeError(
            "parameters must use ID.NAME=JSON_VALUE format"
        ) from error
    if not descriptor_id or not name:
        raise argparse.ArgumentTypeError(
            "parameters must use ID.NAME=JSON_VALUE format"
        )
    return descriptor_id, name, parameter_value


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "data" / "integers.csv",
        help="output CSV path (default: data/integers.csv)",
    )
    parser.add_argument("--start", type=int, default=1, help="first integer (default: 1)")
    parser.add_argument("--end", type=int, default=100, help="last integer (default: 100)")
    parser.add_argument(
        "--descriptor",
        action="append",
        dest="descriptor_ids",
        help="descriptor ID to calculate; repeat to select multiple (defaults preserve the initial dataset columns)",
    )
    parser.add_argument(
        "--parameter",
        action="append",
        type=_parse_parameter,
        default=[],
        metavar="ID.NAME=JSON_VALUE",
        help="override a declared descriptor parameter",
    )
    parser.add_argument(
        "--extensions",
        type=Path,
        default=PROJECT_ROOT / "extensions",
        help="trusted extension directory (default: extensions/)",
    )
    parser.add_argument(
        "--store",
        type=Path,
        default=default_store_path(),
        help="persistent calculation store path",
    )
    parser.add_argument(
        "--list-descriptors",
        action="store_true",
        help="list registered built-in and discovered descriptors",
    )
    arguments = parser.parse_args()
    registry = create_registry(arguments.extensions)
    if arguments.list_descriptors:
        for descriptor in registry:
            print(
                f"{descriptor.id}\t{descriptor.csv_column}\t"
                f"{descriptor.output_type.value}\t{descriptor.name}"
            )
        return

    overrides: dict[str, dict[str, object]] = {}
    for descriptor_id, name, value in arguments.parameter:
        overrides.setdefault(descriptor_id, {})[name] = value
    generate_dataset(
        arguments.output,
        start=arguments.start,
        end=arguments.end,
        descriptor_ids=(
            tuple(arguments.descriptor_ids) if arguments.descriptor_ids else None
        ),
        registry=registry,
        parameter_overrides=overrides,
        store_path=arguments.store,
    )


if __name__ == "__main__":
    main()
