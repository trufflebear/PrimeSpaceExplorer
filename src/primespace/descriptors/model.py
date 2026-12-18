"""Public descriptor interface and calculation-result validation."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from enum import Enum
import inspect
import json
import math
import re
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from primespace.math import MathContext

_IDENTIFIER = re.compile(r"^[a-z][a-z0-9]*(?:[.-][a-z0-9]+)*$")
_COLUMN = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
_PARAMETER = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


class OutputType(str, Enum):
    """Supported scalar value types returned by descriptors."""

    INTEGER = "integer"
    REAL = "real"
    BOOLEAN = "boolean"
    CATEGORICAL = "categorical"


class DescriptorValidationError(ValueError):
    """Raised when descriptor metadata is invalid."""


class DescriptorResultError(ValueError):
    """Raised when a descriptor calculation returns an invalid value."""


@dataclass(frozen=True)
class Descriptor:
    """Descriptor contract for built-in and community calculations.

    ``calculate`` receives an integer, a reusable :class:`MathContext`, and a
    mapping containing the declared parameters (including their defaults).
    Return ``None`` for an undefined or inapplicable value.
    """

    id: str
    name: str
    description: str
    version: str
    output_type: OutputType
    csv_column: str
    calculate: Callable[[int, "MathContext", Mapping[str, Any]], Any]
    dependencies: tuple[str, ...] = ()
    parameters: Mapping[str, Any] = field(default_factory=dict)
    calculation_identity: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "parameters", MappingProxyType(dict(self.parameters)))

    @property
    def effective_calculation_identity(self) -> str:
        """Return the stable calculation identity, defaulting to ID plus version."""
        return self.calculation_identity or f"{self.id}@{self.version}"

    def parameters_with(
        self, overrides: Mapping[str, Any] | None = None
    ) -> dict[str, Any]:
        """Return declared defaults with validated overrides applied."""
        if overrides is not None and not isinstance(overrides, Mapping):
            raise DescriptorValidationError("descriptor overrides must be a mapping")
        supplied = dict(overrides or {})
        if not all(isinstance(key, str) for key in supplied):
            raise DescriptorValidationError("descriptor parameter names must be strings")
        unknown = supplied.keys() - self.parameters.keys()
        if unknown:
            raise DescriptorValidationError(
                f"unknown parameters for {self.id}: {', '.join(sorted(unknown))}"
            )
        values = dict(self.parameters)
        values.update(supplied)
        return values

    def compute(
        self,
        n: int,
        math_api: "MathContext",
        overrides: Mapping[str, Any] | None = None,
    ) -> Any:
        """Calculate and type-check one value using defaults plus overrides."""
        if isinstance(n, bool) or not isinstance(n, int):
            raise TypeError("descriptor input must be an integer")
        if n < 1:
            raise ValueError("descriptor input must be positive")
        values = self.parameters_with(overrides)
        result = self.calculate(n, math_api, values)
        if result is None:
            return None

        valid = False
        if self.output_type is OutputType.INTEGER:
            valid = isinstance(result, int) and not isinstance(result, bool)
        elif self.output_type is OutputType.REAL:
            valid = (
                isinstance(result, int)
                and not isinstance(result, bool)
            ) or (
                isinstance(result, float)
                and math.isfinite(result)
            )
        elif self.output_type is OutputType.BOOLEAN:
            valid = isinstance(result, bool)
        elif self.output_type is OutputType.CATEGORICAL:
            valid = isinstance(result, str)
        if not valid:
            raise DescriptorResultError(
                f"descriptor {self.id} returned {result!r}, "
                f"expected {self.output_type.value} or None"
            )
        return result


def validate_descriptor(descriptor: object) -> Descriptor:
    """Validate metadata for one descriptor and return it."""
    if not isinstance(descriptor, Descriptor):
        raise DescriptorValidationError("extension entries must be Descriptor instances")
    if not isinstance(descriptor.id, str) or not _IDENTIFIER.fullmatch(descriptor.id):
        raise DescriptorValidationError(
            "descriptor id must be lowercase and use letters, digits, dots, or hyphens"
        )
    for field_name in ("name", "description", "version"):
        value = getattr(descriptor, field_name)
        if not isinstance(value, str) or not value.strip():
            raise DescriptorValidationError(f"descriptor {field_name} must be non-empty")
    if not isinstance(descriptor.output_type, OutputType):
        raise DescriptorValidationError("descriptor output_type must be an OutputType")
    if (
        not isinstance(descriptor.csv_column, str)
        or not _COLUMN.fullmatch(descriptor.csv_column)
    ):
        raise DescriptorValidationError(
            "descriptor csv_column must be a non-empty CSV-safe identifier"
        )
    if not callable(descriptor.calculate):
        raise DescriptorValidationError("descriptor calculate must be callable")
    if descriptor.calculation_identity is not None and (
        not isinstance(descriptor.calculation_identity, str)
        or not descriptor.calculation_identity.strip()
    ):
        raise DescriptorValidationError(
            "descriptor calculation_identity must be non-empty when provided"
        )
    try:
        inspect.signature(descriptor.calculate).bind(1, object(), {})
    except (TypeError, ValueError) as error:
        raise DescriptorValidationError(
            "descriptor calculate must accept (n, math_api, parameters)"
        ) from error
    if not isinstance(descriptor.dependencies, tuple) or not all(
        isinstance(item, str) and item.strip() for item in descriptor.dependencies
    ):
        raise DescriptorValidationError("descriptor dependencies must be non-empty strings")
    if not isinstance(descriptor.parameters, Mapping):
        raise DescriptorValidationError("descriptor parameters must be a mapping")
    if not all(
        isinstance(key, str) and _PARAMETER.fullmatch(key)
        for key in descriptor.parameters
    ):
        raise DescriptorValidationError(
            "descriptor parameter names must be CSV-safe identifiers"
        )
    try:
        json.dumps(dict(descriptor.parameters), allow_nan=False)
    except (TypeError, ValueError) as error:
        raise DescriptorValidationError(
            "descriptor parameter defaults must be JSON-serialisable"
        ) from error
    return descriptor
