"""Shared calculation service with persistent and in-process result reuse."""

from __future__ import annotations

from collections import OrderedDict
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path
from threading import RLock
from typing import Any

from primespace.descriptors import Descriptor, OutputType
from primespace.math import MathContext

from .identity import (
    MATH_API_VERSION,
    CalculationIdentity,
    descriptor_identity,
    series_identity,
)
from .store import (
    CalculationIdentityCollision,
    CalculationRecord,
    CalculationStatus,
    CalculationStore,
    _validate_result,
)

_DEFAULT_MEMORY_CACHE_SIZE = 2048


def default_store_path() -> Path:
    """Return the user-local store path, overridable for testing or portability."""
    override = os.environ.get("PRIMESPACE_CALCULATION_STORE")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".primespace" / "calculations.sqlite3"


def _software_version() -> str:
    try:
        return version("primespace-explorer")
    except PackageNotFoundError:
        return "0.1.0"


_SOFTWARE_VERSION = _software_version()


def _unique_identity_map(
    identities: Sequence[CalculationIdentity],
) -> dict[str, CalculationIdentity]:
    unique: dict[str, CalculationIdentity] = {}
    for identity in identities:
        prior = unique.get(identity.key)
        if (
            prior is not None
            and prior.canonical_description != identity.canonical_description
        ):
            raise CalculationIdentityCollision(
                "SHA-256 key matched different descriptions in one request"
            )
        unique[identity.key] = identity
    return unique


@dataclass(frozen=True)
class DescriptorRequest:
    """One descriptor calculation request for a finite batch."""

    descriptor: Descriptor
    n: int
    parameters: Mapping[str, Any] | None = None
    provenance: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class CalculationOutcome:
    """A stored result and whether this request reused an existing record."""

    record: CalculationRecord
    cache_hit: bool

    @property
    def value(self) -> Any:
        return self.record.value


@dataclass(frozen=True)
class CalculationStats:
    """Observable store and in-memory cache counters."""

    permanent_records: int
    cache_hits: int
    cache_misses: int
    new_calculations: int
    failed_calculations: int
    incomplete_calculations: int
    storage_bytes: int
    memory_cache_entries: int
    memory_cache_capacity: int
    cache_rebuild_status: str


class CalculationService:
    """One public service for descriptor and future series calculations."""

    def __init__(
        self,
        path: Path | None = None,
        *,
        math_api: MathContext | None = None,
        memory_cache_capacity: int = _DEFAULT_MEMORY_CACHE_SIZE,
    ) -> None:
        if (
            isinstance(memory_cache_capacity, bool)
            or not isinstance(memory_cache_capacity, int)
            or memory_cache_capacity < 0
        ):
            raise ValueError("memory_cache_capacity must be a non-negative integer")
        self.store = CalculationStore(path or default_store_path())
        self.math_api = math_api or MathContext()
        self._memory_cache_capacity = memory_cache_capacity
        self._memory_cache: OrderedDict[str, CalculationRecord] = OrderedDict()
        self._lock = RLock()
        self._counters = {
            "cache_hits": 0,
            "cache_misses": 0,
            "new_calculations": 0,
        }
        self._cache_rebuild_status = "not run"

    def close(self) -> None:
        """Close the underlying store."""
        self.store.close()

    def __enter__(self) -> "CalculationService":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()

    def _remember(self, record: CalculationRecord) -> None:
        if self._memory_cache_capacity == 0:
            return
        self._memory_cache[record.calculation_key] = record
        self._memory_cache.move_to_end(record.calculation_key)
        while len(self._memory_cache) > self._memory_cache_capacity:
            self._memory_cache.popitem(last=False)

    def _memory_lookup(
        self, identity: CalculationIdentity
    ) -> CalculationRecord | None:
        record = self._memory_cache.get(identity.key)
        if record is None:
            return None
        if record.canonical_description != identity.canonical_description:
            raise CalculationIdentityCollision(
                "SHA-256 key matched a different canonical calculation description"
            )
        self._memory_cache.move_to_end(identity.key)
        return record

    def calculate_descriptor(
        self,
        descriptor: Descriptor,
        n: int,
        parameters: Mapping[str, Any] | None = None,
        *,
        provenance: Mapping[str, Any] | None = None,
    ) -> CalculationOutcome:
        """Calculate or retrieve one descriptor result from the shared store."""
        return self.calculate_descriptors(
            (DescriptorRequest(descriptor, n, parameters, provenance),)
        )[0]

    def calculate_descriptors(
        self, requests: Sequence[DescriptorRequest]
    ) -> tuple[CalculationOutcome, ...]:
        """Calculate or retrieve a batch of descriptor results atomically.

        Batches are bounded by the caller so large generation jobs do not
        materialise an entire dataset in memory.
        """
        identities = tuple(
            descriptor_identity(
                request.descriptor, request.n, request.parameters
            )
            for request in requests
        )
        with self._lock:
            known: dict[str, CalculationRecord] = {}
            existing: set[str] = set()
            unresolved: dict[str, CalculationIdentity] = {}
            identity_map = _unique_identity_map(identities)
            for identity in identities:
                cached = self._memory_lookup(identity)
                if cached is not None:
                    known[identity.key] = cached
                    existing.add(identity.key)
                else:
                    unresolved[identity.key] = identity_map[identity.key]

            pending_entries: list[dict[str, Any]] = []
            pending_keys: list[str] = []
            calculation_error: tuple[CalculationIdentity, BaseException] | None = None
            if unresolved:
                with self.store.transaction():
                    database_records = self.store.lookup_many(tuple(unresolved.values()))
                    for key, record in database_records.items():
                        known[key] = record
                        existing.add(key)

                    missing_by_key: dict[str, DescriptorRequest] = {}
                    for request, identity in zip(requests, identities):
                        if identity.key not in known:
                            missing_by_key.setdefault(identity.key, request)

                    for key, request in missing_by_key.items():
                        descriptor = request.descriptor
                        identity = unresolved[key]
                        try:
                            value = descriptor.compute(
                                request.n, self.math_api, request.parameters
                            )
                        except BaseException as error:
                            calculation_error = (identity, error)
                            break
                        pending_keys.append(key)
                        pending_entries.append(
                            {
                                "calculation_key": identity.key,
                                "canonical_description": identity.canonical_description,
                                "result_value": value,
                                "result_type": descriptor.output_type.value,
                                "status": "undefined" if value is None else "success",
                                "software_version": _SOFTWARE_VERSION,
                                "math_api_version": MATH_API_VERSION,
                                "descriptor_id": descriptor.id,
                                "descriptor_version": descriptor.version,
                                "extension_id": (
                                    descriptor.id.split(".", 1)[0]
                                    if not descriptor.id.startswith("prime.")
                                    else None
                                ),
                                "provenance": dict(request.provenance or {}),
                            }
                        )

                    if pending_entries:
                        saved = self.store.save_many(tuple(pending_entries))
                        for key, (record, was_inserted) in zip(pending_keys, saved):
                            known[key] = record
                            if was_inserted:
                                self._counters["new_calculations"] += 1
                            else:
                                existing.add(key)
                    if calculation_error is not None:
                        identity, error = calculation_error
                        attempt_status = (
                            CalculationStatus.FAILED
                            if isinstance(error, Exception)
                            else CalculationStatus.INCOMPLETE
                        )
                        self.store.record_attempt(
                            identity.key,
                            identity.canonical_description,
                            error,
                            attempt_status,
                        )

            key_counts = Counter(identity.key for identity in identities)
            self._counters["cache_hits"] += sum(
                count for key, count in key_counts.items() if key in existing
            )
            self._counters["cache_misses"] += sum(
                1 for identity in identities if identity.key not in existing
            )
            for record in known.values():
                self._remember(record)

            if calculation_error is not None:
                _, error = calculation_error
                raise error

            outcomes = []
            for identity in identities:
                outcomes.append(
                    CalculationOutcome(
                        known[identity.key],
                        identity.key in existing,
                    )
                )
            return tuple(outcomes)

    def cached_descriptor_values(
        self,
        descriptor: Descriptor,
        integers: Sequence[int],
        parameters: Mapping[str, Any] | None = None,
    ) -> dict[int, CalculationRecord | None]:
        """Return persisted values for a finite integer set without calculating."""
        identities = tuple(
            descriptor_identity(descriptor, n, parameters) for n in integers
        )
        with self._lock:
            found: dict[str, CalculationRecord] = {}
            missing: dict[str, CalculationIdentity] = {}
            identity_map = _unique_identity_map(identities)
            for identity in identities:
                record = self._memory_lookup(identity)
                if record is not None:
                    found[identity.key] = record
                else:
                    missing[identity.key] = identity_map[identity.key]
            if missing:
                found.update(self.store.lookup_many(tuple(missing.values())))
            self._counters["cache_hits"] += sum(
                identity.key in found for identity in identities
            )
            self._counters["cache_misses"] += sum(
                identity.key not in found for identity in identities
            )
            result: dict[int, CalculationRecord | None] = {}
            for n, identity in zip(integers, identities):
                record = found.get(identity.key)
                result[n] = record
                if record is not None:
                    self._remember(record)
            return result

    def calculate_value(
        self,
        identity: CalculationIdentity,
        output_type: OutputType,
        calculate: Callable[[], Any],
        *,
        provenance: Mapping[str, Any] | None = None,
    ) -> CalculationOutcome:
        """Calculate an arbitrary typed result under a canonical identity.

        This entry point supports future indexed series terms. The caller must
        include generator ID/version, parameters, sequence index, dependency
        versions, and the mathematical API version in ``identity``.
        """
        with self._lock:
            cached = self._memory_lookup(identity)
            if cached is not None:
                self._counters["cache_hits"] += 1
                return CalculationOutcome(cached, True)
            calculation_error: BaseException | None = None
            record: CalculationRecord | None = None
            inserted = False
            cache_hit = False
            with self.store.transaction():
                cached = self.store.lookup(
                    identity.key, identity.canonical_description
                )
                if cached is not None:
                    record = cached
                    cache_hit = True
                else:
                    try:
                        value = calculate()
                        _validate_result(
                            output_type.value,
                            "undefined" if value is None else "success",
                            value,
                        )
                    except BaseException as error:
                        calculation_error = error
                        attempt_status = (
                            CalculationStatus.FAILED
                            if isinstance(error, Exception)
                            else CalculationStatus.INCOMPLETE
                        )
                        self.store.record_attempt(
                            identity.key,
                            identity.canonical_description,
                            error,
                            attempt_status,
                        )
                    else:
                        description = json.loads(identity.canonical_description)
                        descriptor = description.get("descriptor")
                        record, inserted = self.store.save(
                            calculation_key_value=identity.key,
                            canonical_description=identity.canonical_description,
                            result_value=value,
                            result_type=output_type.value,
                            status="undefined" if value is None else "success",
                            software_version=_SOFTWARE_VERSION,
                            math_api_version=description["math_api_version"],
                            descriptor_id=descriptor.get("id") if descriptor else None,
                            descriptor_version=descriptor.get("version") if descriptor else None,
                            extension_id=None,
                            provenance=provenance,
                        )
            if calculation_error is not None:
                self._counters["cache_misses"] += 1
                raise calculation_error
            if record is None:
                raise RuntimeError("calculation transaction completed without a result")
            if cache_hit:
                self._counters["cache_hits"] += 1
            else:
                self._counters["cache_misses"] += 1
            self._remember(record)
            if inserted:
                self._counters["new_calculations"] += 1
            return CalculationOutcome(record, cache_hit or not inserted)

    def calculate_series_term(
        self,
        generator_id: str,
        generator_version: str,
        calculation_identity: str,
        index: int,
        parameters: Mapping[str, Any],
        output_type: OutputType,
        calculate: Callable[[int, Mapping[str, Any]], Any],
        *,
        dependencies: tuple[str, ...] = (),
        provenance: Mapping[str, Any] | None = None,
    ) -> CalculationOutcome:
        """Calculate/cache one indexed series term for future generators."""
        identity = series_identity(
            generator_id,
            generator_version,
            calculation_identity,
            index,
            parameters,
            dependencies=dependencies,
            math_api_version=MATH_API_VERSION,
            output_type=output_type.value,
        )
        return self.calculate_value(
            identity,
            output_type,
            lambda: calculate(index, parameters),
            provenance=provenance,
        )

    def clear_cache(self) -> None:
        """Clear only the rebuildable in-memory cache, never permanent records."""
        with self._lock:
            self._memory_cache.clear()
            self.math_api.clear_cache()

    def rebuild_cache(self) -> int:
        """Rebuild the in-memory cache from recent permanent records."""
        with self._lock:
            self._memory_cache.clear()
            self.math_api.clear_cache()
            try:
                records = self.store.recent_records(self._memory_cache_capacity)
                for record in records:
                    self._remember(record)
                self.store.rebuild_indexes()
            except Exception as error:
                self._cache_rebuild_status = f"failed: {error}"
                raise
            self._cache_rebuild_status = "complete"
            return len(records)

    def stats(self) -> CalculationStats:
        """Return current counters and permanent-store measurements."""
        with self._lock:
            return CalculationStats(
                permanent_records=self.store.count(),
                cache_hits=self._counters["cache_hits"],
                cache_misses=self._counters["cache_misses"],
                new_calculations=self._counters["new_calculations"],
                failed_calculations=self.store.count_failed_attempts(),
                incomplete_calculations=self.store.count_incomplete_attempts(),
                storage_bytes=self.store.storage_size(),
                memory_cache_entries=len(self._memory_cache),
                memory_cache_capacity=self._memory_cache_capacity,
                cache_rebuild_status=self._cache_rebuild_status,
            )
