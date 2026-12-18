"""Descriptor registration, lookup, and trusted local extension discovery."""

from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path
import sys

from .builtins import BUILTIN_DESCRIPTORS
from .model import Descriptor, DescriptorValidationError, validate_descriptor


class DescriptorRegistry:
    """In-memory registry for built-in and discovered descriptors."""

    def __init__(self) -> None:
        self._by_id: dict[str, Descriptor] = {}
        self._columns: dict[str, str] = {
            "n": "dataset.integer",
            "factorisation": "core.factorisation",
        }

    def register(self, descriptor: Descriptor) -> None:
        """Validate and register one descriptor, rejecting ID/column collisions."""
        descriptor = validate_descriptor(descriptor)
        if descriptor.id in self._by_id:
            raise DescriptorValidationError(f"duplicate descriptor id: {descriptor.id}")
        if descriptor.csv_column in self._columns:
            owner = self._columns[descriptor.csv_column]
            raise DescriptorValidationError(
                f"CSV column {descriptor.csv_column!r} is already used by {owner}"
            )
        self._by_id[descriptor.id] = descriptor
        self._columns[descriptor.csv_column] = descriptor.id

    def get(self, descriptor_id: str) -> Descriptor:
        """Look up a descriptor by stable ID."""
        try:
            return self._by_id[descriptor_id]
        except KeyError:
            raise KeyError(f"unknown descriptor ID: {descriptor_id}") from None

    def __contains__(self, descriptor_id: object) -> bool:
        return descriptor_id in self._by_id

    def __iter__(self):
        return iter(self._by_id.values())

    def descriptors(self) -> tuple[Descriptor, ...]:
        """Return descriptors in registration order."""
        return tuple(self._by_id.values())

    def select(self, descriptor_ids: tuple[str, ...] | list[str]) -> tuple[Descriptor, ...]:
        """Resolve an ordered selection of IDs and reject duplicates."""
        if not all(isinstance(descriptor_id, str) for descriptor_id in descriptor_ids):
            raise DescriptorValidationError("descriptor IDs must be strings")
        if len(set(descriptor_ids)) != len(descriptor_ids):
            raise DescriptorValidationError("descriptor selection contains duplicate IDs")
        return tuple(self.get(descriptor_id) for descriptor_id in descriptor_ids)

    def discover_directory(self, directory: Path) -> tuple[Descriptor, ...]:
        """Import trusted Python extension files containing DESCRIPTORS.

        Each module must expose a DESCRIPTORS iterable of Descriptor instances.
        No exceptions are ignored; malformed modules or duplicate IDs fail with
        a path-specific error.
        """
        directory = Path(directory)
        if not directory.is_dir():
            raise FileNotFoundError(f"descriptor extension directory not found: {directory}")

        discovered: list[Descriptor] = []
        for path in sorted(directory.rglob("*.py")):
            if path.name == "__init__.py":
                continue
            module_hash = hashlib.sha256(
                str(path.resolve()).encode("utf-8")
            ).hexdigest()[:16]
            module_name = f"_primespace_extension_{module_hash}"
            spec = importlib.util.spec_from_file_location(module_name, path)
            if spec is None or spec.loader is None:
                raise ImportError(f"cannot load descriptor extension: {path}")
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            try:
                spec.loader.exec_module(module)
            except Exception as error:
                sys.modules.pop(module_name, None)
                raise ImportError(f"failed to load descriptor extension {path}: {error}") from error
            if not hasattr(module, "DESCRIPTORS"):
                raise DescriptorValidationError(
                    f"extension {path} must declare DESCRIPTORS"
                )
            entries = module.DESCRIPTORS
            if not isinstance(entries, (tuple, list)):
                raise DescriptorValidationError(
                    f"extension {path} DESCRIPTORS must be a tuple or list"
                )
            try:
                discovered.extend(validate_descriptor(entry) for entry in entries)
            except DescriptorValidationError as error:
                raise DescriptorValidationError(f"extension {path}: {error}") from error

        ids = [descriptor.id for descriptor in discovered]
        if len(ids) != len(set(ids)):
            raise DescriptorValidationError("duplicate descriptor IDs among extensions")
        columns = [descriptor.csv_column for descriptor in discovered]
        if len(columns) != len(set(columns)):
            raise DescriptorValidationError("duplicate CSV columns among extensions")
        for descriptor in discovered:
            if descriptor.id in self._by_id:
                raise DescriptorValidationError(
                    f"duplicate descriptor id: {descriptor.id}"
                )
            if descriptor.csv_column in self._columns:
                raise DescriptorValidationError(
                    f"CSV column {descriptor.csv_column!r} is already in use"
                )
        for descriptor in discovered:
            self.register(descriptor)
        return tuple(discovered)

    def dataset_status(self, metadata: dict) -> tuple[dict[str, object], ...]:
        """Report which registered descriptors are present in dataset metadata."""
        included = {
            entry["id"]: entry
            for entry in metadata.get("descriptors", [])
            if isinstance(entry, dict) and isinstance(entry.get("id"), str)
        }
        statuses = []
        for descriptor in self._by_id.values():
            saved = included.get(descriptor.id)
            statuses.append(
                {
                    "id": descriptor.id,
                    "installed": True,
                    "calculated": saved is not None,
                    "version_matches": (
                        (
                            saved.get("version") == descriptor.version
                            and saved.get(
                                "calculation_identity",
                                descriptor.effective_calculation_identity,
                            )
                            == descriptor.effective_calculation_identity
                        )
                        if saved
                        else None
                    ),
                    "csv_column": descriptor.csv_column,
                }
            )
        for descriptor_id, saved in included.items():
            if descriptor_id not in self._by_id:
                statuses.append(
                    {
                        "id": descriptor_id,
                        "installed": False,
                        "calculated": True,
                        "version_matches": None,
                        "csv_column": saved["csv_column"],
                    }
                )
        return tuple(statuses)


def create_registry(extension_directory: Path | None = None) -> DescriptorRegistry:
    """Create a registry with built-ins and optional local community extensions."""
    registry = DescriptorRegistry()
    for descriptor in BUILTIN_DESCRIPTORS:
        registry.register(descriptor)
    if extension_directory is not None:
        registry.discover_directory(extension_directory)
    return registry
