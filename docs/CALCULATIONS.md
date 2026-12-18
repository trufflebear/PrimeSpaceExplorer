# Persistent calculation store

## Design and format

The shared store is a local SQLite database. Its `calculations` table is an
immutable ledger of successful and valid-undefined results. Indexed keys make
individual lookups and overlap reuse efficient without loading the complete
history into memory. SQLite transactions and a unique calculation key provide
atomic writes and consistent access across application processes; the standard
library `sqlite3` module adds no package dependency.

The alternatives were evaluated as follows:

- **Append-only JSONL alone:** transparent and streamable, but every lookup
  requires a linear scan or a separate in-memory index. The latter grows with
  history and has to be rebuilt after a restart.
- **JSONL ledger plus SQLite index:** lookup is fast, but each result requires
  coordinating two files. An interruption between the ledger append and
  index update requires recovery logic to reconcile them.
- **SQLite ledger (selected):** record and index updates share one transaction.
  SQLite backup creates a portable full-store copy; a versioned JSONL export
  remains available for inspection and interchange.

The application uses `CalculationService`, not direct file access. The default
store is `%USERPROFILE%\.primespace\calculations.sqlite3` on Windows and
`~/.primespace/calculations.sqlite3` on macOS/Linux. Override it with
`PRIMESPACE_CALCULATION_STORE` or a CLI `--store` argument.

## Calculation identity

The key schema is `primespace.calculation-key`, version `1`, with key format
`sha256-v1:<64 lowercase hex characters>`. SHA-256 is calculated over UTF-8
canonical JSON. Canonicalization sorts object keys, removes serializer
whitespace, normalizes Unicode strings to NFC, preserves JSON types (so `1`,
`1.0`, and `true` differ), and rejects non-finite floats and unsupported
objects.

A descriptor identity contains:

- Descriptor ID, descriptor version, and `calculation_identity`.
- Output type and declared dependencies.
- Effective parameters, including defaults.
- `MATH_API_VERSION`.
- The positive input integer.

`calculation_identity` defaults to `<descriptor-id>@<descriptor-version>`.
Descriptor authors must change it or bump the version whenever the
calculation changes. Increment `MATH_API_VERSION` when a shared mathematical
API meaning changes. This currently invalidates all descriptor keys when
changed; it deliberately favors safety over narrow dependency-specific
invalidation.

The series-term identity helper includes generator ID, generator version,
calculation identity, parameters, dependency names, math API version, output
type, and sequence index. Series generators are not implemented yet, but
`CalculationService.calculate_series_term()` can store a term independently.
Descriptor results calculated on those values still use the same descriptor
identity and store.

The full canonical description is stored beside each key. Retrieval recomputes
the identity and compares the full description; a hash collision cannot turn
one calculation into another. A second result for an existing identity is
accepted only if its type, status, and value match. Conflicting results raise
an explicit error; history is never overwritten.

## Records, failures, and provenance

Each immutable result record stores the key and canonical description, input,
exact JSON result and result type, status, calculation timestamp, software and
math API versions, descriptor/extension identity and version where applicable,
effective parameters, provenance, and a SHA-256 integrity digest.

Statuses on result records are `success` and `undefined`. `None` is a valid,
cacheable undefined result. Failed and interrupted calculations are recorded
separately as `failed` or `incomplete` attempts and are never used as results.
On an interrupted Python calculation, the transaction commits the incomplete
attempt but no result. If the process is forcibly terminated, SQLite rolls back
the uncommitted transaction; the next request sees a cache miss and retries.

Python integers are serialized as JSON integers, preserving arbitrary
precision. Real-valued results remain finite JSON numbers. CSV exports retain
integer lexemes for real descriptors that return an integer.

## Cache and concurrency

The indexed SQLite ledger is the persistent lookup cache. A rebuildable,
in-process LRU (default capacity 2,048, configurable through the
`CalculationService` constructor) avoids repeated database reads. `clear_cache()`
clears only that LRU; permanent records remain. `rebuild_cache()` reloads the
most recent in-memory entries and runs SQLite `REINDEX`.

Uncached batches hold a SQLite immediate write transaction while checking,
calculating, and committing. This prevents two processes from calculating the
same missing identity concurrently and ensures a complete batch or its
successfully calculated prefix is recorded atomically. WAL readers can
continue while a batch is being computed, but other writers wait until it
finishes. Keep batches bounded; the dataset generator uses 1,000 integers per
batch.

SQLite transaction rollback protects against partial records. Record triggers
reject updates and deletes. Every lookup verifies the record digest and
canonical identity; `verify` scans the database and reports corruption without
repairing or replacing evidence.

Hit/miss/new-calculation counters are scoped to a `CalculationService`
instance. Permanent record counts, storage size, and failed/incomplete attempt
counts come from the store. The app exposes these statistics and cache
clear/rebuild controls.

### Local benchmark

On the development Windows machine with Python 3.14.8, dataset generation was
timed with the eight default built-in descriptors. Each run wrote a CSV and
used a fresh temporary SQLite store for the first pass; the repeat pass reused
that store. Timing excludes `tracemalloc`.

| Range | First generation | Repeated generation | SQLite store | CSV |
|---|---:|---:|---:|---:|
| 1–1,000 | 1.32 s | 0.74 s | 6.87 MiB | 42,655 bytes |
| 1–100,000 | 169.06 s | 78.61 s | 722.35 MiB | 5,309,299 bytes |

A separate traced run of 1–1,000 peaked at 21.09 MiB of Python-tracked
allocations. Generation is processed in batches of 1,000 integers, so request
and result objects are bounded by the batch rather than the full range.
SQLite storage grows substantially because every descriptor result is retained
with its calculation identity and provenance; check free disk space before
generating large ranges. These figures are a local baseline, not a performance
guarantee; hardware, filesystem, SQLite version, descriptor set, and extension
costs affect results.

The benchmark can be repeated with an isolated store, for example:

```powershell
python scripts\generate_dataset.py --start 1 --end 100000 `
  --output $env:TEMP\integers-100000.csv `
  --store $env:TEMP\calculations-100000.sqlite3
```

## Integration

- **Dataset generation:** descriptor values use the same service and are
  reused for overlapping ranges. CSV columns and values remain compatible.
  Companion metadata stores descriptor IDs, versions, calculation identities,
  parameters, range, and key/store schema versions. CSV is an export, not the
  permanent history.
- **Integer Landscape:** cached values missing from a selected CSV are shown
  from the shared store. An explicit button calculates and persists missing
  values for the dataset-covered viewport with progress feedback; ordinary
  rendering does not start descriptor calculations.
- **Future series and experiments:** use this service rather than feature-local
  cache files. The series helper keys each term by index, and descriptor
  calculations on its integer outputs use the ordinary shared descriptor
  identities.

## Backup, restore, inspection

SQLite backup includes both result records and failure attempts:

```powershell
python scripts\manage_calculations.py backup data\calculations-backup.sqlite3
python scripts\manage_calculations.py verify
```

Versioned JSONL exports contain validated successful/undefined result records
and can be restored into a store:

```powershell
python scripts\manage_calculations.py export-jsonl data\calculations.jsonl
python scripts\manage_calculations.py import-jsonl data\calculations.jsonl
python scripts\manage_calculations.py inspect sha256-v1:<key>
python scripts\manage_calculations.py attempts sha256-v1:<key>
python scripts\manage_calculations.py stats
python scripts\manage_calculations.py rebuild-cache
```

JSONL import verifies each record and never replaces an existing record.
SQLite backup is the full-fidelity option because it also retains failed and
incomplete attempt history.
