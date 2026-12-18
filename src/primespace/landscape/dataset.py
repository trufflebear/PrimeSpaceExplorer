"""Streaming reader for CSV datasets and their descriptor metadata."""

import csv
import json
import math
from pathlib import Path
from typing import Any

from primespace.descriptors import (
    DescriptorRegistry,
    OutputType,
    metadata_path_for,
    read_dataset_metadata,
)


class DatasetError(ValueError):
    """Raised when a dataset is invalid or cannot serve a requested viewport."""


class MissingDescriptorData(DatasetError):
    """Raised when a registered descriptor has not been generated in a dataset."""


class DatasetReader:
    """Read only the requested consecutive rows from a CSV dataset."""

    def __init__(self, path: Path, registry: DescriptorRegistry) -> None:
        self.path = Path(path)
        if not self.path.is_file():
            raise FileNotFoundError(f"dataset not found: {self.path}")
        self.metadata_path = metadata_path_for(self.path)
        if not self.metadata_path.is_file():
            raise DatasetError(f"dataset metadata not found: {self.metadata_path}")
        self.metadata = read_dataset_metadata(self.metadata_path)
        self.range_start = self.metadata["range"]["start"]
        self.range_end = self.metadata["range"]["end"]
        self.registry = registry
        self._descriptor_metadata = {
            entry["id"]: entry for entry in self.metadata["descriptors"]
        }
        self._columns: set[str] = set()
        with self.path.open(newline="", encoding="utf-8") as dataset_file:
            reader = csv.reader(dataset_file)
            try:
                fieldnames = next(reader)
            except StopIteration:
                raise DatasetError(f"dataset is empty: {self.path}") from None
        if len(fieldnames) != len(set(fieldnames)):
            raise DatasetError("dataset CSV contains duplicate column names")
        if not {"n", "factorisation"}.issubset(fieldnames):
            raise DatasetError("dataset CSV must contain n and factorisation columns")
        self._columns = set(fieldnames)

    def descriptor_status(self, descriptor_id: str) -> str:
        """Return available, missing, or stale for one installed descriptor."""
        descriptor = self.registry.get(descriptor_id)
        saved = self._descriptor_metadata.get(descriptor_id)
        if saved is None or saved["csv_column"] not in self._columns:
            return "missing"
        if (
            saved["version"] != descriptor.version
            or saved["csv_column"] != descriptor.csv_column
            or saved.get(
                "calculation_identity", descriptor.effective_calculation_identity
            )
            != descriptor.effective_calculation_identity
        ):
            return "stale"
        return "available"

    def read_viewport(
        self, start: int, end: int, descriptor_ids: tuple[str, ...]
    ) -> dict[int, dict[str, Any]]:
        """Stream only rows in the requested range and selected columns."""
        if start < self.range_start or end > self.range_end or end < start:
            raise DatasetError(
                f"requested range [{start}, {end}] is outside dataset coverage "
                f"[{self.range_start}, {self.range_end}]"
            )
        selected = []
        for descriptor_id in descriptor_ids:
            status = self.descriptor_status(descriptor_id)
            if status != "available":
                raise MissingDescriptorData(
                    f"descriptor {descriptor_id} is {status} in this dataset"
                )
            descriptor = self.registry.get(descriptor_id)
            selected.append((descriptor, self._descriptor_metadata[descriptor_id]["csv_column"]))

        wanted_columns = {"n", "factorisation", *(column for _, column in selected)}
        result: dict[int, dict[str, Any]] = {}
        previous_n = self.range_start - 1
        with self.path.open(newline="", encoding="utf-8") as dataset_file:
            reader = csv.DictReader(dataset_file)
            if reader.fieldnames is None or not wanted_columns.issubset(reader.fieldnames):
                raise DatasetError("dataset is missing a required CSV column")
            for raw_row in reader:
                try:
                    n = int(raw_row["n"])
                except (TypeError, ValueError) as error:
                    raise DatasetError(f"invalid integer in dataset row {reader.line_num}") from error
                if n != previous_n + 1:
                    raise DatasetError(
                        f"dataset integers are not consecutive at row {reader.line_num}"
                    )
                previous_n = n
                if n < start:
                    continue
                if n > end:
                    break
                try:
                    factorisation = tuple(
                        (int(prime), int(exponent))
                        for prime, exponent in json.loads(raw_row["factorisation"])
                    )
                except (TypeError, ValueError, json.JSONDecodeError) as error:
                    raise DatasetError(
                        f"invalid factorisation for n={n}"
                    ) from error
                values = {"factorisation": factorisation}
                for descriptor, column in selected:
                    values[column] = _parse_value(raw_row[column], descriptor.output_type, n)
                    if column != descriptor.csv_column:
                        values[descriptor.csv_column] = values[column]
                result[n] = values
        if len(result) != end - start + 1:
            raise DatasetError(
                f"dataset is missing rows in requested range [{start}, {end}]"
            )
        return result


def _parse_value(raw: str, output_type: OutputType, n: int) -> Any:
    if raw == "null":
        return None
    try:
        if output_type is OutputType.INTEGER:
            if not raw or raw.strip() != raw:
                raise ValueError
            return int(raw)
        if output_type is OutputType.REAL:
            if raw and raw.lstrip("-").isdigit():
                return int(raw)
            value = float(raw)
            if not math.isfinite(value):
                raise ValueError
            return value
        if output_type is OutputType.BOOLEAN:
            if raw == "true":
                return True
            if raw == "false":
                return False
            raise ValueError
        return raw
    except ValueError as error:
        raise DatasetError(f"invalid {output_type.value} value {raw!r} for n={n}") from error
