"""SQLite-backed immutable calculation records and portable JSONL interchange."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import sqlite3
import time
from threading import RLock
from typing import Any, Iterator, Mapping

from primespace.descriptors import OutputType

from .identity import CalculationIdentity, canonical_json

RECORD_SCHEMA_VERSION = 1
STORE_SCHEMA_VERSION = 1
_RECORD_FIELDS = (
    "calculation_key",
    "canonical_description",
    "input_json",
    "result_json",
    "result_type",
    "status",
    "calculated_at",
    "software_version",
    "math_api_version",
    "descriptor_id",
    "descriptor_version",
    "extension_id",
    "parameters_json",
    "provenance_json",
)


class CalculationStoreError(RuntimeError):
    """Base error for persistent calculation-store failures."""


class CalculationIdentityCollision(CalculationStoreError):
    """Raised when a hash key is associated with a different description."""


class CalculationConflict(CalculationStoreError):
    """Raised when one calculation identity produces conflicting records."""


class CalculationRecordCorrupt(CalculationStoreError):
    """Raised when a stored or imported calculation record fails validation."""


class CalculationStatus(str, Enum):
    """Persisted result and non-result attempt states."""

    SUCCESS = "success"
    UNDEFINED = "undefined"
    FAILED = "failed"
    INCOMPLETE = "incomplete"


@dataclass(frozen=True)
class CalculationRecord:
    """Immutable historical result plus its calculation provenance."""

    calculation_key: str
    canonical_description: str
    input_json: str
    result_json: str
    result_type: str
    status: str
    calculated_at: str
    software_version: str
    math_api_version: str
    descriptor_id: str | None
    descriptor_version: str | None
    extension_id: str | None
    parameters_json: str
    provenance_json: str
    record_digest: str

    @property
    def value(self) -> Any:
        """Return the exact JSON value recorded for this result."""
        return json.loads(self.result_json)

    @property
    def parameters(self) -> Mapping[str, Any]:
        """Return a fresh mapping of the effective calculation parameters."""
        return json.loads(self.parameters_json)

    @property
    def provenance(self) -> Mapping[str, Any]:
        """Return a fresh mapping of the original calculation provenance."""
        return json.loads(self.provenance_json)

    def export_dict(self) -> dict[str, Any]:
        """Return the versioned JSONL representation of this record."""
        return {
            "record_schema_version": RECORD_SCHEMA_VERSION,
            **{field: getattr(self, field) for field in _RECORD_FIELDS},
            "record_digest": self.record_digest,
        }


@dataclass(frozen=True)
class IntegrityReport:
    """Result of a read-only database and record integrity scan."""

    checked_records: int
    issues: tuple[str, ...]
    sqlite_status: str

    @property
    def valid(self) -> bool:
        return self.sqlite_status == "ok" and not self.issues


@dataclass(frozen=True)
class CalculationAttempt:
    """A failed or incomplete attempt that is never served as a result."""

    calculation_key: str
    canonical_description: str
    attempted_at: str
    status: str
    error_type: str
    error_message: str


def _record_payload(fields: Mapping[str, Any]) -> dict[str, Any]:
    return {field: fields[field] for field in _RECORD_FIELDS}


def _record_digest(fields: Mapping[str, Any]) -> str:
    import hashlib

    return hashlib.sha256(canonical_json(_record_payload(fields)).encode("utf-8")).hexdigest()


def _require_canonical_json(value: Any, raw: str, label: str) -> None:
    try:
        canonical = canonical_json(value)
    except ValueError as error:
        raise CalculationRecordCorrupt(f"record {label} JSON is invalid: {error}") from error
    if raw != canonical:
        raise CalculationRecordCorrupt(f"record {label} JSON is not canonical")


def _validate_result(result_type: str, status: str, value: Any) -> None:
    try:
        output_type = OutputType(result_type)
    except ValueError as error:
        raise CalculationRecordCorrupt(f"unsupported result type: {result_type}") from error
    if status == "undefined":
        if value is not None:
            raise CalculationRecordCorrupt("undefined calculation result must be null")
        return
    if status != "success" or value is None:
        raise CalculationRecordCorrupt(f"invalid calculation status: {status}")
    valid = False
    if output_type is OutputType.INTEGER:
        valid = isinstance(value, int) and not isinstance(value, bool)
    elif output_type is OutputType.REAL:
        valid = (
            isinstance(value, int) and not isinstance(value, bool)
        ) or (
            isinstance(value, float) and math.isfinite(value)
        )
    elif output_type is OutputType.BOOLEAN:
        valid = isinstance(value, bool)
    elif output_type is OutputType.CATEGORICAL:
        valid = isinstance(value, str)
    if not valid:
        raise CalculationRecordCorrupt(
            f"result value {value!r} does not match output type {result_type}"
        )


def _make_record(fields: Mapping[str, Any]) -> CalculationRecord:
    expected = set(_RECORD_FIELDS) | {"record_digest"}
    if set(fields) != expected:
        raise CalculationRecordCorrupt("record fields do not match schema version 1")
    nullable = {"descriptor_id", "descriptor_version", "extension_id"}
    if any(
        not isinstance(fields[field], str)
        for field in _RECORD_FIELDS
        if field not in nullable
    ):
        raise CalculationRecordCorrupt("record fields must be strings")
    if any(
        fields[field] is not None and not isinstance(fields[field], str)
        for field in nullable
    ):
        raise CalculationRecordCorrupt("optional record fields must be strings or null")
    if fields["descriptor_id"] == "":
        raise CalculationRecordCorrupt("descriptor_id must be null or non-empty")
    if fields["descriptor_version"] == "":
        raise CalculationRecordCorrupt("descriptor_version must be null or non-empty")
    if fields["extension_id"] == "":
        raise CalculationRecordCorrupt("extension_id must be null or non-empty")
    try:
        identity = CalculationIdentity.from_canonical(fields["canonical_description"])
        value = json.loads(fields["result_json"])
        description = json.loads(fields["canonical_description"])
        parameters = json.loads(fields["parameters_json"])
        provenance = json.loads(fields["provenance_json"])
        input_value = json.loads(fields["input_json"])
        datetime.fromisoformat(fields["calculated_at"])
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise CalculationRecordCorrupt(f"record contains invalid structured data: {error}") from error
    if identity.key != fields["calculation_key"]:
        raise CalculationRecordCorrupt("record key does not match its canonical description")
    if not isinstance(description, dict):
        raise CalculationRecordCorrupt("canonical description must be an object")
    if input_value != description.get("input"):
        raise CalculationRecordCorrupt("record input does not match its canonical description")
    _require_canonical_json(input_value, fields["input_json"], "input")
    if parameters != description.get("parameters", {}):
        raise CalculationRecordCorrupt("record parameters do not match its canonical description")
    _require_canonical_json(parameters, fields["parameters_json"], "parameters")
    if not isinstance(provenance, dict):
        raise CalculationRecordCorrupt("record provenance must be an object")
    _require_canonical_json(provenance, fields["provenance_json"], "provenance")
    _require_canonical_json(value, fields["result_json"], "result")
    if not isinstance(fields["record_digest"], str) or _record_digest(fields) != fields["record_digest"]:
        raise CalculationRecordCorrupt("record integrity digest does not match")
    _validate_result(fields["result_type"], fields["status"], value)
    if fields["math_api_version"] != description.get("math_api_version"):
        raise CalculationRecordCorrupt("record mathematical API version does not match its description")
    descriptor = description.get("descriptor")
    if descriptor is not None:
        if not isinstance(descriptor, dict):
            raise CalculationRecordCorrupt("descriptor identity must be an object")
        if (
            fields["descriptor_id"] != descriptor.get("id")
            or fields["descriptor_version"] != descriptor.get("version")
            or fields["result_type"] != descriptor.get("output_type")
        ):
            raise CalculationRecordCorrupt("record descriptor metadata does not match its description")
    else:
        if fields["descriptor_id"] is not None or fields["descriptor_version"] is not None:
            raise CalculationRecordCorrupt("non-descriptor record contains descriptor metadata")
        if fields["result_type"] != description.get("output_type"):
            raise CalculationRecordCorrupt("record result type does not match its description")
    return CalculationRecord(**dict(fields))


class CalculationStore:
    """Portable SQLite ledger of immutable calculation results.

    SQLite transactions make each record atomic. The unique calculation key
    prevents duplicate history entries; the canonical description and record
    digest are rechecked on every read.
    """

    def __init__(self, path: Path) -> None:
        self.path = Path(path).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = RLock()
        self._connection = sqlite3.connect(
            self.path, timeout=30, isolation_level=None, check_same_thread=False
        )
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA busy_timeout = 30000")
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.execute("PRAGMA journal_mode = WAL")
        self._connection.execute("PRAGMA synchronous = NORMAL")
        self._initialise()

    def _initialise(self) -> None:
        with self._lock:
            version = self._connection.execute("PRAGMA user_version").fetchone()[0]
            if version > STORE_SCHEMA_VERSION:
                raise CalculationStoreError(
                    f"store schema {version} is newer than supported schema "
                    f"{STORE_SCHEMA_VERSION}"
                )
            if version == 0:
                existing = self._connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' "
                    "AND name NOT LIKE 'sqlite_%'"
                ).fetchall()
                if existing:
                    raise CalculationStoreError(
                        "unversioned calculation store contains unknown tables"
                    )
            self._connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS calculations (
                    calculation_key TEXT PRIMARY KEY,
                    canonical_description TEXT NOT NULL,
                    input_json TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    result_type TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('success', 'undefined')),
                    calculated_at TEXT NOT NULL,
                    software_version TEXT NOT NULL,
                    math_api_version TEXT NOT NULL,
                    descriptor_id TEXT,
                    descriptor_version TEXT,
                    extension_id TEXT,
                    parameters_json TEXT NOT NULL,
                    provenance_json TEXT NOT NULL,
                    record_digest TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_calculations_descriptor
                    ON calculations(descriptor_id, descriptor_version);
                CREATE TABLE IF NOT EXISTS calculation_attempts (
                    attempt_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    calculation_key TEXT NOT NULL,
                    canonical_description TEXT NOT NULL,
                    attempted_at TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('failed', 'incomplete')),
                    error_type TEXT NOT NULL,
                    error_message TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_calculation_attempts_key
                    ON calculation_attempts(calculation_key, attempted_at);
                CREATE TRIGGER IF NOT EXISTS calculations_no_update
                    BEFORE UPDATE ON calculations
                    BEGIN SELECT RAISE(ABORT, 'calculation records are immutable'); END;
                CREATE TRIGGER IF NOT EXISTS calculations_no_delete
                    BEFORE DELETE ON calculations
                    BEGIN SELECT RAISE(ABORT, 'calculation records are permanent'); END;
                CREATE TRIGGER IF NOT EXISTS attempts_no_update
                    BEFORE UPDATE ON calculation_attempts
                    BEGIN SELECT RAISE(ABORT, 'calculation attempts are immutable'); END;
                CREATE TRIGGER IF NOT EXISTS attempts_no_delete
                    BEFORE DELETE ON calculation_attempts
                    BEGIN SELECT RAISE(ABORT, 'calculation attempts are permanent'); END;
                """
            )
            self._connection.execute(f"PRAGMA user_version = {STORE_SCHEMA_VERSION}")

    def close(self) -> None:
        """Close the database connection."""
        with self._lock:
            self._connection.close()

    def __enter__(self) -> "CalculationStore":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """Run an atomic write transaction; nested operations share the lock."""
        with self._lock:
            owns_transaction = not self._connection.in_transaction
            if owns_transaction:
                while True:
                    try:
                        self._connection.execute("BEGIN IMMEDIATE")
                        break
                    except sqlite3.OperationalError as error:
                        if "locked" not in str(error).lower() and "busy" not in str(error).lower():
                            raise
                        time.sleep(0.05)
            try:
                yield
                if owns_transaction:
                    self._connection.execute("COMMIT")
            except BaseException:
                if owns_transaction and self._connection.in_transaction:
                    self._connection.execute("ROLLBACK")
                raise

    def lookup(
        self, calculation_key_value: str, canonical_description: str | None = None
    ) -> CalculationRecord | None:
        """Look up and validate one result, optionally checking its full identity."""
        with self._lock:
            row = self._connection.execute(
                "SELECT * FROM calculations WHERE calculation_key = ?",
                (calculation_key_value,),
            ).fetchone()
            if row is None:
                return None
            fields = dict(row)
            digest = fields.pop("record_digest")
            fields["record_digest"] = digest
            record = _make_record(fields)
            if (
                canonical_description is not None
                and record.canonical_description != canonical_description
            ):
                raise CalculationIdentityCollision(
                    "SHA-256 key matched a different canonical calculation description"
                )
            return record

    def lookup_many(
        self, identities: tuple[CalculationIdentity, ...]
    ) -> dict[str, CalculationRecord]:
        """Look up multiple identities in bounded SQL batches."""
        found: dict[str, CalculationRecord] = {}
        with self._lock:
            for offset in range(0, len(identities), 500):
                group = identities[offset : offset + 500]
                if not group:
                    continue
                identity_by_key: dict[str, CalculationIdentity] = {}
                for identity in group:
                    prior = identity_by_key.get(identity.key)
                    if (
                        prior is not None
                        and prior.canonical_description
                        != identity.canonical_description
                    ):
                        raise CalculationIdentityCollision(
                            "SHA-256 key matched different descriptions in one lookup"
                        )
                    identity_by_key[identity.key] = identity
                placeholders = ",".join("?" for _ in group)
                rows = self._connection.execute(
                    f"SELECT * FROM calculations WHERE calculation_key IN ({placeholders})",
                    tuple(identity.key for identity in group),
                )
                for row in rows:
                    record = _make_record(dict(row))
                    requested = identity_by_key[record.calculation_key]
                    if record.canonical_description != requested.canonical_description:
                        raise CalculationIdentityCollision(
                            "SHA-256 key matched a different canonical calculation description"
                        )
                    found[record.calculation_key] = record
        return found

    def save(
        self,
        *,
        calculation_key_value: str,
        canonical_description: str,
        result_value: Any,
        result_type: str,
        status: str,
        software_version: str,
        math_api_version: str,
        descriptor_id: str | None,
        descriptor_version: str | None,
        extension_id: str | None,
        provenance: Mapping[str, Any] | None = None,
    ) -> tuple[CalculationRecord, bool]:
        """Insert one record without replacing history; return (record, inserted)."""
        identity = CalculationIdentity.from_canonical(canonical_description)
        if identity.key != calculation_key_value:
            raise CalculationRecordCorrupt("calculation key does not match description")
        description = json.loads(canonical_description)
        fields = {
            "calculation_key": calculation_key_value,
            "canonical_description": canonical_description,
            "input_json": canonical_json(description.get("input")),
            "result_json": canonical_json(result_value),
            "result_type": result_type,
            "status": status,
            "calculated_at": datetime.now(timezone.utc).isoformat(),
            "software_version": software_version,
            "math_api_version": math_api_version,
            "descriptor_id": descriptor_id,
            "descriptor_version": descriptor_version,
            "extension_id": extension_id,
            "parameters_json": canonical_json(description.get("parameters", {})),
            "provenance_json": canonical_json(dict(provenance or {})),
        }
        _validate_result(result_type, status, result_value)
        digest = _record_digest(fields)
        values = {**fields, "record_digest": digest}
        record = _make_record(values)
        with self.transaction():
            row = self._connection.execute(
                "SELECT * FROM calculations WHERE calculation_key = ?",
                (calculation_key_value,),
            ).fetchone()
            if row is not None:
                existing = _make_record(dict(row))
                if existing.canonical_description != canonical_description:
                    raise CalculationIdentityCollision(
                        "SHA-256 key matched a different canonical calculation description"
                    )
                if (
                    existing.result_json != record.result_json
                    or existing.result_type != record.result_type
                    or existing.status != record.status
                ):
                    raise CalculationConflict(
                        "the same calculation identity already has a different result"
                    )
                return existing, False
            self._connection.execute(
                """
                INSERT INTO calculations (
                    calculation_key, canonical_description, input_json, result_json,
                    result_type, status, calculated_at, software_version,
                    math_api_version, descriptor_id, descriptor_version, extension_id,
                    parameters_json, provenance_json, record_digest
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                tuple(values[field] for field in _RECORD_FIELDS)
                + (values["record_digest"],),
            )
            return record, True

    def save_many(
        self, entries: tuple[dict[str, Any], ...]
    ) -> tuple[tuple[CalculationRecord, bool], ...]:
        """Persist a batch atomically while preserving existing records."""
        pending: dict[str, CalculationRecord] = {}
        for entry in entries:
            identity = CalculationIdentity.from_canonical(entry["canonical_description"])
            if identity.key != entry["calculation_key"]:
                raise CalculationRecordCorrupt("calculation key does not match description")
            description = json.loads(entry["canonical_description"])
            fields = {
                **entry,
                "input_json": canonical_json(description.get("input")),
                "parameters_json": canonical_json(description.get("parameters", {})),
                "provenance_json": canonical_json(dict(entry.get("provenance", {}))),
                "calculated_at": entry.get(
                    "calculated_at", datetime.now(timezone.utc).isoformat()
                ),
            }
            fields.pop("provenance", None)
            _validate_result(fields["result_type"], fields["status"], fields["result_value"])
            fields["result_json"] = canonical_json(fields.pop("result_value"))
            fields["record_digest"] = _record_digest(fields)
            record = _make_record(fields)
            previous = pending.get(record.calculation_key)
            if previous is not None and (
                previous.canonical_description != record.canonical_description
                or previous.result_json != record.result_json
                or previous.result_type != record.result_type
                or previous.status != record.status
            ):
                raise CalculationConflict(
                    "one batch contains conflicting results for the same calculation"
                )
            pending[record.calculation_key] = record

        inserted: dict[str, tuple[CalculationRecord, bool]] = {}
        with self.transaction():
            keys = tuple(pending)
            existing_records: dict[str, CalculationRecord] = {}
            for offset in range(0, len(keys), 500):
                group = keys[offset : offset + 500]
                placeholders = ",".join("?" for _ in group)
                rows = self._connection.execute(
                    "SELECT * FROM calculations WHERE calculation_key IN "
                    f"({placeholders})",
                    group,
                )
                for row in rows:
                    existing = _make_record(dict(row))
                    existing_records[existing.calculation_key] = existing

            new_records = []
            for key, record in pending.items():
                existing = existing_records.get(key)
                if existing is not None:
                    if existing.canonical_description != record.canonical_description:
                        raise CalculationIdentityCollision(
                            "SHA-256 key matched a different canonical calculation description"
                        )
                    if (
                        existing.result_json != record.result_json
                        or existing.result_type != record.result_type
                        or existing.status != record.status
                    ):
                        raise CalculationConflict(
                            "the same calculation identity already has a different result"
                        )
                    inserted[key] = (existing, False)
                else:
                    inserted[key] = (record, True)
                    new_records.append(record)

            if new_records:
                self._connection.executemany(
                    """
                    INSERT INTO calculations (
                        calculation_key, canonical_description, input_json, result_json,
                        result_type, status, calculated_at, software_version,
                        math_api_version, descriptor_id, descriptor_version, extension_id,
                        parameters_json, provenance_json, record_digest
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        tuple(getattr(record, field) for field in _RECORD_FIELDS)
                        + (record.record_digest,)
                        for record in new_records
                    ),
                )
        return tuple(inserted[CalculationIdentity.from_canonical(entry["canonical_description"]).key]
                     for entry in entries)

    def count(self) -> int:
        """Return the number of permanent result records."""
        with self._lock:
            return int(
                self._connection.execute("SELECT COUNT(*) FROM calculations").fetchone()[0]
            )

    def count_failed_attempts(self) -> int:
        """Return the number of persistently recorded failed calculations."""
        with self._lock:
            return int(
                self._connection.execute(
                    "SELECT COUNT(*) FROM calculation_attempts WHERE status = 'failed'"
                ).fetchone()[0]
            )

    def count_incomplete_attempts(self) -> int:
        """Return the number of persistently recorded interrupted calculations."""
        with self._lock:
            return int(
                self._connection.execute(
                    "SELECT COUNT(*) FROM calculation_attempts WHERE status = 'incomplete'"
                ).fetchone()[0]
            )

    def record_failure(
        self,
        calculation_key_value: str,
        canonical_description: str,
        error: Exception,
    ) -> None:
        """Append a failed attempt without creating a result-cache entry."""
        self.record_attempt(
            calculation_key_value,
            canonical_description,
            error,
            CalculationStatus.FAILED,
        )

    def record_attempt(
        self,
        calculation_key_value: str,
        canonical_description: str,
        error: BaseException,
        status: CalculationStatus,
    ) -> None:
        """Append a failed or incomplete attempt without creating a result."""
        identity = CalculationIdentity.from_canonical(canonical_description)
        if identity.key != calculation_key_value:
            raise CalculationRecordCorrupt("attempt key does not match description")
        if status not in {CalculationStatus.FAILED, CalculationStatus.INCOMPLETE}:
            raise ValueError("attempt status must be failed or incomplete")
        with self._lock:
            self._connection.execute(
                """
                INSERT INTO calculation_attempts (
                    calculation_key, canonical_description, attempted_at,
                    status, error_type, error_message
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    calculation_key_value,
                    canonical_description,
                    datetime.now(timezone.utc).isoformat(),
                    status.value,
                    type(error).__name__,
                    str(error),
                ),
            )

    def attempts_for(self, calculation_key_value: str) -> tuple[CalculationAttempt, ...]:
        """Return immutable failure/incomplete attempt history for a key."""
        with self._lock:
            rows = self._connection.execute(
                "SELECT calculation_key, canonical_description, attempted_at, "
                "status, error_type, error_message FROM calculation_attempts "
                "WHERE calculation_key = ? ORDER BY attempt_id",
                (calculation_key_value,),
            ).fetchall()
            return tuple(CalculationAttempt(**dict(row)) for row in rows)

    def iter_records(self) -> Iterator[CalculationRecord]:
        """Yield validated records without materialising the full store."""
        with self._lock:
            cursor = self._connection.execute(
                "SELECT * FROM calculations ORDER BY calculated_at, calculation_key"
            )
            for row in cursor:
                yield _make_record(dict(row))

    def storage_size(self) -> int:
        """Return the database and SQLite journal bytes currently on disk."""
        total = 0
        for candidate in (
            self.path,
            Path(str(self.path) + "-wal"),
            Path(str(self.path) + "-shm"),
        ):
            if candidate.exists():
                total += candidate.stat().st_size
        return total

    def verify(self) -> IntegrityReport:
        """Check SQLite structure and every calculation record without repairing it."""
        issues: list[str] = []
        with self._lock:
            sqlite_status = self._connection.execute("PRAGMA integrity_check").fetchone()[0]
            if sqlite_status != "ok":
                issues.append(f"SQLite integrity check: {sqlite_status}")
            cursor = self._connection.execute(
                "SELECT * FROM calculations ORDER BY calculated_at, calculation_key"
            )
            checked = 0
            for row in cursor:
                checked += 1
                key = row["calculation_key"]
                try:
                    _make_record(dict(row))
                except CalculationRecordCorrupt as error:
                    issues.append(f"{key}: {error}")
            attempts = self._connection.execute(
                "SELECT calculation_key, canonical_description, attempted_at, "
                "status, error_type, error_message FROM calculation_attempts "
                "ORDER BY attempt_id"
            )
            for attempt in attempts:
                try:
                    identity = CalculationIdentity.from_canonical(
                        attempt["canonical_description"]
                    )
                    datetime.fromisoformat(attempt["attempted_at"])
                    if identity.key != attempt["calculation_key"]:
                        raise CalculationRecordCorrupt(
                            "attempt key does not match canonical description"
                        )
                    if attempt["status"] not in {
                        CalculationStatus.FAILED.value,
                        CalculationStatus.INCOMPLETE.value,
                    }:
                        raise CalculationRecordCorrupt("unsupported attempt status")
                    if not attempt["error_type"]:
                        raise CalculationRecordCorrupt("attempt has no error type")
                except (CalculationRecordCorrupt, ValueError) as error:
                    issues.append(
                        f"attempt {attempt['calculation_key']}: {error}"
                    )
        return IntegrityReport(checked, tuple(issues), sqlite_status)

    def rebuild_indexes(self) -> None:
        """Rebuild SQLite's derived indexes from immutable permanent records."""
        with self._lock:
            self._connection.execute("REINDEX calculations")

    def backup(self, destination: Path) -> Path:
        """Create an atomic SQLite backup using SQLite's online backup API."""
        destination = Path(destination).expanduser().resolve()
        if destination == self.path:
            raise ValueError("backup destination must differ from the live store")
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(destination.name + ".tmp")
        if temporary.exists():
            temporary.unlink()
        try:
            with self._lock:
                backup_connection = sqlite3.connect(temporary)
                try:
                    self._connection.backup(backup_connection)
                    result = backup_connection.execute("PRAGMA integrity_check").fetchone()[0]
                    if result != "ok":
                        raise CalculationStoreError(f"backup integrity check failed: {result}")
                finally:
                    backup_connection.close()
            temporary.replace(destination)
        finally:
            if temporary.exists():
                temporary.unlink()
        return destination

    def export_jsonl(self, destination: Path) -> Path:
        """Atomically export all permanent records as UTF-8 JSON Lines."""
        destination = Path(destination).expanduser().resolve()
        if destination == self.path:
            raise ValueError("JSONL destination must differ from the live SQLite store")
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(destination.name + ".tmp")
        try:
            with temporary.open("w", encoding="utf-8", newline="\n") as output:
                for record in self.iter_records():
                    output.write(canonical_json(record.export_dict()))
                    output.write("\n")
                output.flush()
                os.fsync(output.fileno())
            temporary.replace(destination)
        finally:
            if temporary.exists():
                temporary.unlink()
        return destination

    def import_jsonl(self, source: Path) -> tuple[int, int]:
        """Import validated JSONL records without overwriting existing history."""
        inserted = 0
        existing = 0
        with Path(source).open(encoding="utf-8") as input_file:
            for line_number, line in enumerate(input_file, 1):
                if not line.strip():
                    continue
                try:
                    exported = json.loads(line)
                    if not isinstance(exported, dict):
                        raise CalculationRecordCorrupt("JSONL entry must be an object")
                    version = exported.pop("record_schema_version", None)
                    if version != RECORD_SCHEMA_VERSION:
                        raise CalculationRecordCorrupt(
                            f"unsupported record schema version: {version!r}"
                        )
                    record = _make_record(exported)
                    saved, was_inserted = self.insert_record(record)
                    if was_inserted:
                        inserted += 1
                    else:
                        existing += 1
                except (json.JSONDecodeError, CalculationStoreError, ValueError) as error:
                    raise CalculationRecordCorrupt(
                        f"invalid JSONL record on line {line_number}: {error}"
                    ) from error
        return inserted, existing

    def insert_record(self, record: CalculationRecord) -> tuple[CalculationRecord, bool]:
        """Import an existing immutable record without changing its provenance."""
        fields = {
            field: getattr(record, field)
            for field in _RECORD_FIELDS
        }
        fields["record_digest"] = record.record_digest
        validated = _make_record(fields)
        with self.transaction():
            row = self._connection.execute(
                "SELECT * FROM calculations WHERE calculation_key = ?",
                (validated.calculation_key,),
            ).fetchone()
            if row is not None:
                existing = _make_record(dict(row))
                if existing.canonical_description != validated.canonical_description:
                    raise CalculationIdentityCollision(
                        "SHA-256 key matched a different canonical calculation description"
                    )
                if existing.record_digest != validated.record_digest:
                    raise CalculationConflict(
                        "the same calculation identity already has a different historical record"
                    )
                return existing, False
            self._connection.execute(
                """
                INSERT INTO calculations (
                    calculation_key, canonical_description, input_json, result_json,
                    result_type, status, calculated_at, software_version,
                    math_api_version, descriptor_id, descriptor_version, extension_id,
                    parameters_json, provenance_json, record_digest
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                tuple(getattr(validated, field) for field in _RECORD_FIELDS)
                + (validated.record_digest,),
            )
            return validated, True

    def recent_records(self, limit: int) -> tuple[CalculationRecord, ...]:
        """Return the most recently calculated records for rebuilding a small cache."""
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
            raise ValueError("limit must be a non-negative integer")
        with self._lock:
            rows = self._connection.execute(
                "SELECT * FROM calculations ORDER BY calculated_at DESC, "
                "calculation_key LIMIT ?",
                (limit,),
            ).fetchall()
            return tuple(_make_record(dict(row)) for row in reversed(rows))
