"""Descriptor definitions and registry."""

from .builtins import DEFAULT_DESCRIPTOR_IDS
from .model import (
    Descriptor,
    DescriptorResultError,
    DescriptorValidationError,
    OutputType,
)
from .metadata import (
    build_dataset_metadata,
    metadata_path_for,
    read_dataset_metadata,
    write_dataset_metadata,
)
from .registry import DescriptorRegistry, create_registry

__all__ = [
    "DEFAULT_DESCRIPTOR_IDS",
    "Descriptor",
    "DescriptorRegistry",
    "DescriptorResultError",
    "DescriptorValidationError",
    "OutputType",
    "build_dataset_metadata",
    "create_registry",
    "metadata_path_for",
    "read_dataset_metadata",
    "write_dataset_metadata",
]
