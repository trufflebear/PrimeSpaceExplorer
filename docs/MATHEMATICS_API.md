# Public PrimeSpace mathematics API

Descriptor authors should import the supported API from `primespace.math`.
The implementation in `primespace.core` is an internal package; extensions
should not depend on its internal module layout.

## Reusable context

`MathContext` owns an extendable smallest-prime-factor table and caches
factorisations so multiple descriptors can share work for the same integer.
The dataset generator clears per-integer cached factorizations after each CSV
row, keeping memory use bounded by a row's calculations rather than the whole
requested range.

Public `MathContext` methods:

- Prime arithmetic: `is_prime`, `next_prime`, `previous_prime`,
  `primes_in_range(start, end)` (inclusive), and `prime_count(n)` (primes at
  most `n`).
- Factorisation: `factorisation`, `prime_factors`,
  `prime_factors_with_multiplicity`, `distinct_prime_factors`,
  `largest_prime_factor`, `smallest_prime_factor`, `radical`,
  `sum_prime_factors`, and `product_prime_factors`.
- Divisors: `divisors`, `proper_divisors`, `divisor_count`, and `sum_divisors`.
- Valuations: `valuation`, `valuation_vector`, and `support`.
- PrimeSpace geometry: `squared_shell_rank`.
- Number theory: `mobius`, `euler_totient`, and `residue_class`.

The module also exports `gcd`, `lcm`, `SPFTable`, `ValuationVector`,
`valuation_vector`, `reconstruct`, `l1_distance`, `l2_squared_distance`,
`l2_distance`, `linfinity_distance`, `l1_norm`, `l2_squared_norm`, `l2_norm`,
`linfinity_norm`, and `squared_shell_rank`.

`n` arguments are positive integers. The factorisation of 1 is empty;
`largest_prime_factor(1)` and `smallest_prime_factor(1)` return `None`.
`previous_prime(2)` also returns `None`. Undefined mathematical results use
`None`, not zero. Divisors are returned as an ascending tuple. Integer-valued
operations use exact integer arithmetic; `l2_distance` is the documented
floating-point operation, and its squared counterpart is exact.

These imports and semantics are the supported public API for this initial
release. Additive functions may be introduced in later releases; changes to
existing meanings should be treated as breaking changes.

## Shared calculation service

`primespace.calculations.CalculationService` is the public service for
persisting and reusing descriptor results. Dataset generation and the
Integer Landscape use the same local store; callers should not open or edit
the SQLite file directly.

```python
from primespace.calculations import CalculationService
from primespace.descriptors import create_registry

registry = create_registry()
with CalculationService() as calculations:
    outcome = calculations.calculate_descriptor(
        registry.get("prime.s2"),
        360,
        provenance={"source": "example"},
    )
    print(outcome.value)       # 14
    print(outcome.cache_hit)   # False for a first calculation
```

The service validates descriptor results before persistence. `None` is stored
as a valid undefined result; exceptions and invalid output values are logged
as failed attempts and are never returned as cached results. The returned
`CalculationOutcome` distinguishes a reused record from a newly stored
calculation. `cached_descriptor_values()` reads persisted results without
starting calculations.

`MATH_API_VERSION` is an explicit version included in calculation identity.
Increment it when a shared mathematical API meaning changes. The
`CalculationService` also exposes `calculate_series_term()` for future
indexed generators; include generator ID, version, calculation identity,
parameters, and index when requesting a term.
