"""Lightweight JSON metadata for generated CSV datasets."""

import json
from pathlib import Path
from typing import Any

from .model import Descriptor

DATASET_FORMAT = "primespace-csv"
DATASET_SCHEMA_VERSION = 1


def metadata_path_for(dataset_path: Path) -> Path:
    """Return the sidecar JSON path for a CSV dataset."""
    return Path(dataset_path).with_suffix(".metadata.json")


def build_dataset_metadata(
    start: int,
    end: int,
    descriptors: tuple[Descriptor, ...],
    parameters: dict[str, dict[str, Any]],
    calculation_store: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Create reproducible metadata describing one generated dataset."""
    metadata = {
        "format": DATASET_FORMAT,
        "schema_version": DATASET_SCHEMA_VERSION,
        "range": {"start": start, "end": end},
        "base_columns": ["n", "factorisation"],
        "descriptors": [
            {
                "id": descriptor.id,
                "version": descriptor.version,
                "calculation_identity": descriptor.effective_calculation_identity,
                "csv_column": descriptor.csv_column,
                "parameters": parameters[descriptor.id],
            }
            for descriptor in descriptors
        ],
    }
    if calculation_store is not None:
        metadata["calculation_store"] = dict(calculation_store)
    return metadata


def write_dataset_metadata(path: Path, metadata: dict[str, Any]) -> None:
    """Write metadata as deterministic UTF-8 JSON."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(path.name + ".tmp")
    temporary_path.write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(path)


def read_dataset_metadata(path: Path) -> dict[str, Any]:
    """Read and minimally validate a dataset metadata sidecar."""
    metadata = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(metadata, dict):
        raise ValueError("dataset metadata must be a JSON object")
    if metadata.get("format") != DATASET_FORMAT:
        raise ValueError("unsupported dataset metadata format")
    if metadata.get("schema_version") != DATASET_SCHEMA_VERSION:
        raise ValueError("unsupported dataset schema version")
    integer_range = metadata.get("range")
    if (
        not isinstance(integer_range, dict)
        or type(integer_range.get("start")) is not int
        or type(integer_range.get("end")) is not int
        or integer_range["start"] < 1
        or integer_range["end"] < integer_range["start"]
    ):
        raise ValueError("dataset metadata has an invalid integer range")
    descriptors = metadata.get("descriptors")
    if not isinstance(descriptors, list):
        raise ValueError("dataset metadata descriptors must be a list")
    ids = []
    for descriptor in descriptors:
        if not isinstance(descriptor, dict):
            raise ValueError("dataset metadata descriptor entries must be objects")
        if not all(
            isinstance(descriptor.get(field), str) and descriptor[field]
            for field in ("id", "version", "csv_column")
        ):
            raise ValueError("dataset metadata descriptor is missing identity fields")
        calculation_identity = descriptor.get("calculation_identity")
        if calculation_identity is not None and (
            not isinstance(calculation_identity, str) or not calculation_identity
        ):
            raise ValueError("dataset metadata calculation identity must be non-empty")
        if not isinstance(descriptor.get("parameters"), dict):
            raise ValueError("dataset metadata descriptor parameters must be an object")
        ids.append(descriptor["id"])
    if len(ids) != len(set(ids)):
        raise ValueError("dataset metadata contains duplicate descriptor IDs")
    calculation_store = metadata.get("calculation_store")
    if calculation_store is not None and (
        not isinstance(calculation_store, dict)
        or calculation_store.get("format") != "primespace-sqlite"
        or type(calculation_store.get("schema_version")) is not int
        or not isinstance(calculation_store.get("key_schema"), str)
        or type(calculation_store.get("key_schema_version")) is not int
        or calculation_store.get("hash_algorithm") != "sha256"
    ):
        raise ValueError("dataset metadata has invalid calculation-store identity")
    return metadata
