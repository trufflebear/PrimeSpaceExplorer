# PrimeSpaceExplorer — Data Model

## 1. Separate the concepts

The system must distinguish:

1. Mathematical scope: the domain the user intends to investigate.
2. Dataset coverage: the integers and calculated data currently available.
3. Viewport: the finite interval currently visible in the Integer Landscape.
4. Experiment scope: the domain and parameters used by a particular analysis.
5. Execution state: whether a computation is queued, running, complete, cancelled or failed.

These are not interchangeable.

## 2. Scope

A scope may be finite or unbounded.

Conceptually:

- finite: lower bound and upper bound are specified.
- unbounded: no mathematical upper bound is specified.

The operational request must still be executable: a finite viewport, finite query, stopping condition, analytical operation, or explicitly ongoing search is required.

The user may optionally configure resource limits. Do not impose arbitrary default ceilings on computation time, maximum integer, or result count.

## 3. Integer and factorisation records

An integer record identifies a positive integer.

Factorisation is stored canonically as ordered prime/exponent pairs. The factorisation of 1 is empty.

A sparse valuation vector is mathematically equivalent to the factorisation representation and should not be duplicated without a reason.

Suggested immutable conceptual records:

- `Factorisation`: tuple of `(prime, exponent)` pairs.
- `ValuationVector`: sparse tuple of `(prime, exponent)` pairs.
- `IntegerRecord`: integer plus factorisation/valuation reference or value.

## 4. Descriptor definition

Each descriptor should carry:
- Stable identifier.
- Display name.
- Mathematical definition.
- Description.
- Version.
- Parameters/schema.
- Output type.
- Undefined-value convention.
- References, if applicable.
- Research status.
- Automated tests.

Descriptor calculation should be independent of UI rendering.

The initial implementation uses stable descriptor IDs and CSV column names
recorded separately. Dataset metadata is a companion JSON file that records
the covered integer range, schema version, and each calculated descriptor's
ID, version, column, and effective parameters. A descriptor can therefore be
installed in the registry without being present in a particular dataset.

## 5. Dataset metadata

A dataset should record:
- Dataset ID and name.
- Creation time.
- Mathematical range or scope.
- Coverage status.
- Factorisation generation method/version.
- Descriptor values calculated and their versions.
- Source/application version.
- Storage location.

For generated CSV datasets, the companion file uses the `.metadata.json`
suffix. It records the schema version, finite range, base columns, and the
selected descriptors, including their declared calculation identities and
versions. It also names the calculation-store and key-schema versions, but
does not embed per-integer calculation records. `DescriptorRegistry.dataset_status()`
distinguishes installed descriptors from descriptors calculated into that
dataset and reports whether the installed version and identity match.

The shared calculation ledger is authoritative for individually calculated
results; a CSV dataset is a portable export of selected values, not the
permanent calculation history. A descriptor missing from a dataset can still
be loaded from the shared ledger or calculated into it without regenerating
the CSV.

Dataset extension should be incremental where possible. Extending a finite dataset must not require discarding existing valid data.

## 6. Integer Landscape view definition

A saved view records:
- View ID, name and description.
- Viewport start and end.
- Grid/layout settings.
- Ordered descriptor bands.
- Descriptor IDs and versions.
- Parameters.
- Visual encoding per band.
- Colour scale/legend settings.
- Zoom/detail mode.
- Application/specification version.

The view configuration should be JSON-serialisable.

The current application does not yet save or reload views. When persistence is
added, geometry must include the inclusive start/end range and column count;
the row count is derived. Ordered bands, descriptor versions, visual encodings,
and scale settings belong in the same saved configuration.

## 7. Selection

Shared selection state may contain:
- Selected integer(s).
- Selected contiguous range(s).
- Selected descriptor/value pairs.
- Selection origin/view.
- Dataset and scope context.

The first release needs individual and contiguous-range selection. Design so non-contiguous selections and equivalence-class selections can be added later.

## 8. Experiment

An experiment should record:
- Identity, name and description.
- Scope and dataset.
- Descriptor IDs and versions.
- Parameters and analysis method.
- Execution metadata.
- Result references.
- Research classification.

Do not store only a screenshot when exact underlying values are available.

## 9. Storage

The persistent calculation ledger is a local SQLite file with immutable
calculation rows and indexed SHA-256 keys. SQLite provides atomic writes,
concurrent-reader support, and indexed lookups without loading the complete
history into memory. The application accesses it through the public
`CalculationService`; mathematical and presentation modules do not access the
database file directly.

SQLite's online backup API produces a portable full-store backup. Records can
also be exported and restored as versioned JSONL. CSV remains the dataset
export format. Cache clearing affects only the rebuildable in-memory cache;
it never deletes permanent calculation records. See
`docs/CALCULATIONS.md` for the precise identity and integrity rules.
