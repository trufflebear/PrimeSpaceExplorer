# Descriptor authoring and registry

## Contract

Descriptors are registered in the UI-independent `primespace.descriptors`
registry. Each `Descriptor` supplies:

- A stable lowercase ID, such as `community.my-descriptor`.
- A display name, mathematical description, and version.
- A stable `calculation_identity` for the algorithm. It defaults to
  `<descriptor-id>@<descriptor-version>`; change it or bump the descriptor
  version whenever the mathematical calculation changes.
- An `OutputType`: `INTEGER`, `REAL`, `BOOLEAN`, or `CATEGORICAL`.
- A unique CSV-safe `csv_column` name.
- A `calculate(n, math_api, parameters)` callable.
- Optional declared shared-API dependencies and JSON-serialisable parameter
  defaults.

Calculation results must match the declared type. `None` represents an
undefined or inapplicable value for any output type and is written as the
literal `null` in CSV. Booleans are written as `true` or `false`. IDs and CSV
column names are separately recorded in the dataset metadata; column names
retain their case to preserve the existing `omega` and `Omega` columns.

## Worked example

Create a Python file under `extensions/community/` (or any directory passed
to `--extensions`):

```python
from primespace.descriptors import Descriptor, OutputType


def distinct_factor_sum(n, math_api, parameters):
    return math_api.sum_prime_factors(n, distinct=True)


DESCRIPTORS = (
    Descriptor(
        id="community.distinct-factor-sum",
        name="Distinct prime-factor sum",
        description="Sum of the distinct prime factors; zero for 1.",
        version="1.0.0",
        calculation_identity="distinct-prime-factor-sum-v1",
        output_type=OutputType.INTEGER,
        csv_column="distinct_factor_sum",
        calculate=distinct_factor_sum,
        dependencies=("prime-factorisation",),
    ),
)
```

`MathContext` is provided to every calculation. Use it for factorisation,
prime tests, divisors, valuations, and other shared operations rather than
reimplementing them. A parameterized descriptor can declare defaults with
`parameters={"modulus": 7}` and read `parameters["modulus"]` in its
calculation. Descriptor calculations should be routed through
`CalculationService`; the dataset generator and Landscape do this for
contributors. The service keys results by descriptor ID, version,
calculation identity, effective parameters, declared dependencies, math API
version, and integer.

## Discovery, selection, and testing

The generator discovers Python files recursively under `extensions/`. Each
module must expose a tuple or list named `DESCRIPTORS`. It also accepts a
custom directory with `--extensions`. Discovery and registration errors are
reported; descriptors with duplicate IDs or CSV columns are rejected.

List available built-in and discovered descriptors:

```powershell
python scripts\generate_dataset.py --list-descriptors
```

Select one or more descriptors and a finite integer range:

```powershell
python scripts\generate_dataset.py --start 1 --end 100 `
  --descriptor community.distinct-factor-sum --output data\custom.csv
```

Override a declared parameter with JSON:

```powershell
python scripts\generate_dataset.py --descriptor community.residue `
  --parameter community.residue.modulus=11
```

Run the complete project test suite with `python -m pytest`. Add focused tests
for known mathematical values, edge cases (especially 1 and undefined
results), declared output types, and parameter behavior. Example community
descriptors are in `extensions/examples/`.

To contribute a descriptor, add the module and its tests, run the full suite,
and submit the changes through a Git branch and pull request. Keep the ID and
meaning stable after publication; change the descriptor version when its
mathematical definition changes.

## Trust boundary

Python extensions are executable code. Discovery imports and executes them on
the local computer. Only install or load code you trust; this mechanism does
not sandbox or isolate extensions.
