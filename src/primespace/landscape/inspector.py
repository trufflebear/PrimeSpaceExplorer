"""Renderer-independent selected-integer inspection data."""

from typing import Any

from primespace.calculations import CalculationRecord
from primespace.descriptors import Descriptor
from primespace.math import MathContext, squared_shell_rank


def build_inspector_data(
    n: int,
    bands: tuple[tuple[str, Descriptor], ...],
    dataset_row: dict[str, Any] | None,
    availability: dict[str, str],
    math_api: MathContext | None = None,
    calculation_records: dict[str, CalculationRecord | None] | None = None,
) -> dict[str, Any]:
    """Build exact inspector values using dataset values where available."""
    if isinstance(n, bool) or not isinstance(n, int):
        raise TypeError("n must be an integer")
    if n < 1:
        raise ValueError("n must be positive")
    math_api = math_api or MathContext()
    factors = (
        dataset_row["factorisation"]
        if dataset_row is not None and "factorisation" in dataset_row
        else math_api.factorisation(n)
    )
    descriptor_values = []
    for _, descriptor in bands:
        status = availability.get(descriptor.id, "missing")
        stored_record = (calculation_records or {}).get(descriptor.id)
        if (
            dataset_row is not None
            and descriptor.csv_column in dataset_row
            and status == "available"
        ):
            value = dataset_row[descriptor.csv_column]
            source = "dataset"
        elif stored_record is not None:
            value = stored_record.value
            source = "shared calculation store"
        else:
            value = None
            source = "unavailable"
        descriptor_values.append(
            {
                "id": descriptor.id,
                "name": descriptor.name,
                "value": value,
                "source": source,
            }
        )
    return {
        "n": n,
        "factorisation": factors,
        "valuation_vector": factors,
        "squared_shell_rank": squared_shell_rank(factors),
        "predecessor": n - 1 if n > 1 else None,
        "successor": n + 1,
        "descriptors": tuple(descriptor_values),
    }
