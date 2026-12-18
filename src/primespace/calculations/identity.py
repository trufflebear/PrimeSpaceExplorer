"""Canonical, versioned identities for reusable calculation results."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import hashlib
import json
import math
import unicodedata
from typing import Any

from primespace.descriptors.model import Descriptor

KEY_SCHEMA = "primespace.calculation-key"
KEY_SCHEMA_VERSION = 1
HASH_ALGORITHM = "sha256"
MATH_API_VERSION = "1"


class CalculationIdentityError(ValueError):
    """Raised when a calculation description cannot be canonicalised."""


def _normalise_json(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise CalculationIdentityError("calculation descriptions cannot contain non-finite floats")
        return value
    if isinstance(value, str):
        return unicodedata.normalize("NFC", value)
    if isinstance(value, (list, tuple)):
        return [_normalise_json(item) for item in value]
    if isinstance(value, Mapping):
        normalised: dict[str, Any] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise CalculationIdentityError("calculation description keys must be strings")
            canonical_key = unicodedata.normalize("NFC", key)
            if canonical_key in normalised:
                raise CalculationIdentityError(
                    "calculation description has duplicate keys after Unicode normalisation"
                )
            normalised[canonical_key] = _normalise_json(item)
        return normalised
    raise CalculationIdentityError(
        f"unsupported calculation description value type: {type(value).__name__}"
    )


def canonical_json(value: Any) -> str:
    """Serialise JSON-compatible values deterministically without losing types."""
    normalised = _normalise_json(value)
    try:
        return json.dumps(
            normalised,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
    except (TypeError, ValueError) as error:
        raise CalculationIdentityError(
            f"cannot serialise calculation description: {error}"
        ) from error


def calculation_key(canonical_description: str) -> str:
    """Hash canonical description bytes using the versioned SHA-256 key format."""
    digest = hashlib.sha256(canonical_description.encode("utf-8")).hexdigest()
    return f"{HASH_ALGORITHM}-v{KEY_SCHEMA_VERSION}:{digest}"


def _validate_description(description: Any) -> None:
    if not isinstance(description, dict):
        raise CalculationIdentityError("calculation description must be a JSON object")
    if (
        description.get("key_schema") != KEY_SCHEMA
        or type(description.get("key_schema_version")) is not int
        or description["key_schema_version"] != KEY_SCHEMA_VERSION
        or description.get("hash_algorithm") != HASH_ALGORITHM
    ):
        raise CalculationIdentityError("unsupported calculation key schema")
    if description.get("kind") not in {"descriptor", "series-term"}:
        raise CalculationIdentityError("unsupported calculation kind")
    if not isinstance(description.get("math_api_version"), str) or not description[
        "math_api_version"
    ]:
        raise CalculationIdentityError("calculation description needs a math API version")
    if not isinstance(description.get("parameters"), dict):
        raise CalculationIdentityError("calculation parameters must be an object")
    if not isinstance(description.get("input"), dict):
        raise CalculationIdentityError("calculation input must be an object")
    if description["kind"] == "descriptor":
        descriptor = description.get("descriptor")
        if not isinstance(descriptor, dict) or not all(
            isinstance(descriptor.get(field), str) and descriptor[field]
            for field in (
                "id",
                "version",
                "calculation_identity",
                "output_type",
            )
        ):
            raise CalculationIdentityError("descriptor calculation identity is incomplete")
        dependencies = descriptor.get("dependencies")
        if not isinstance(dependencies, list) or not all(
            isinstance(item, str) and item for item in dependencies
        ):
            raise CalculationIdentityError("descriptor dependencies are invalid")
        integer_input = description["input"].get("integer")
        if type(integer_input) is not int or integer_input < 1:
            raise CalculationIdentityError("descriptor input must be a positive integer")
    else:
        generator = description.get("generator")
        if not isinstance(generator, dict) or not all(
            isinstance(generator.get(field), str) and generator[field]
            for field in ("id", "version", "calculation_identity")
        ):
            raise CalculationIdentityError("series generator identity is incomplete")
        index = description["input"].get("index")
        if type(index) is not int or index < 0:
            raise CalculationIdentityError("series index must be a non-negative integer")
        if not isinstance(description.get("output_type"), str) or not description[
            "output_type"
        ]:
            raise CalculationIdentityError("series output type is missing")
        dependencies = generator.get("dependencies")
        if not isinstance(dependencies, list) or not all(
            isinstance(item, str) and item for item in dependencies
        ):
            raise CalculationIdentityError("series dependencies are invalid")


@dataclass(frozen=True)
class CalculationIdentity:
    """Canonical JSON description and its versioned key."""

    canonical_description: str
    key: str

    @classmethod
    def from_description(cls, description: Mapping[str, Any]) -> "CalculationIdentity":
        normalised = _normalise_json(description)
        _validate_description(normalised)
        canonical = canonical_json(normalised)
        return cls(canonical, calculation_key(canonical))

    @classmethod
    def from_canonical(cls, canonical: str) -> "CalculationIdentity":
        try:
            description = json.loads(canonical)
        except (TypeError, json.JSONDecodeError) as error:
            raise CalculationIdentityError("canonical description is invalid JSON") from error
        if not isinstance(description, dict):
            raise CalculationIdentityError("canonical description must be a JSON object")
        normalised = canonical_json(description)
        if normalised != canonical:
            raise CalculationIdentityError("description is not in canonical JSON form")
        _validate_description(description)
        return cls(canonical, calculation_key(canonical))


def descriptor_identity(
    descriptor: Descriptor,
    n: int,
    overrides: Mapping[str, Any] | None = None,
    *,
    math_api_version: str = MATH_API_VERSION,
) -> CalculationIdentity:
    """Build the canonical identity for one descriptor input and parameter set."""
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise ValueError("descriptor input must be a positive integer")
    if not isinstance(math_api_version, str) or not math_api_version:
        raise ValueError("math_api_version must be a non-empty string")
    parameters = descriptor.parameters_with(overrides)
    description = {
        "key_schema": KEY_SCHEMA,
        "key_schema_version": KEY_SCHEMA_VERSION,
        "hash_algorithm": HASH_ALGORITHM,
        "kind": "descriptor",
        "descriptor": {
            "id": descriptor.id,
            "version": descriptor.version,
            "calculation_identity": descriptor.effective_calculation_identity,
            "output_type": descriptor.output_type.value,
            "dependencies": descriptor.dependencies,
        },
        "math_api_version": math_api_version,
        "parameters": parameters,
        "input": {"integer": n},
    }
    return CalculationIdentity.from_description(description)


def series_identity(
    generator_id: str,
    generator_version: str,
    calculation_identity: str,
    index: int,
    parameters: Mapping[str, Any] | None = None,
    *,
    dependencies: tuple[str, ...] = (),
    math_api_version: str = MATH_API_VERSION,
    output_type: str = "integer",
) -> CalculationIdentity:
    """Build a stable identity for one indexed series-generator term."""
    if not all(
        isinstance(value, str) and value.strip()
        for value in (generator_id, generator_version, calculation_identity)
    ):
        raise ValueError("generator ID, version, and calculation identity must be non-empty")
    if isinstance(index, bool) or not isinstance(index, int) or index < 0:
        raise ValueError("series index must be a non-negative integer")
    if not isinstance(dependencies, tuple) or not all(
        isinstance(dependency, str) and dependency.strip()
        for dependency in dependencies
    ):
        raise ValueError("series dependencies must be a tuple of non-empty strings")
    if not isinstance(math_api_version, str) or not math_api_version:
        raise ValueError("math_api_version must be a non-empty string")
    if not isinstance(output_type, str) or not output_type:
        raise ValueError("output_type must be a non-empty string")
    description = {
        "key_schema": KEY_SCHEMA,
        "key_schema_version": KEY_SCHEMA_VERSION,
        "hash_algorithm": HASH_ALGORITHM,
        "kind": "series-term",
        "generator": {
            "id": generator_id,
            "version": generator_version,
            "calculation_identity": calculation_identity,
            "dependencies": dependencies,
        },
        "math_api_version": math_api_version,
        "output_type": output_type,
        "parameters": dict(parameters or {}),
        "input": {"index": index},
    }
    return CalculationIdentity.from_description(description)
