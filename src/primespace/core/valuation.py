"""Immutable sparse valuation vectors and exact basic operations."""

from collections.abc import Iterable
from dataclasses import dataclass
from math import isqrt, sqrt

PrimeExponent = tuple[int, int]


@dataclass(frozen=True)
class ValuationVector:
    """A sparse, immutable representation of prime exponents."""

    coordinates: tuple[PrimeExponent, ...] = ()

    def __post_init__(self) -> None:
        normalised = tuple(self.coordinates)
        previous_prime = 0
        for pair in normalised:
            if (
                not isinstance(pair, tuple)
                or len(pair) != 2
                or isinstance(pair[0], bool)
                or isinstance(pair[1], bool)
                or not isinstance(pair[0], int)
                or not isinstance(pair[1], int)
            ):
                raise TypeError("valuation pairs must be (prime, exponent) integer tuples")
            prime, exponent = pair
            if prime <= 1 or exponent < 1:
                raise ValueError("valuation coordinates require prime > 1 and exponent > 0")
            if any(prime % divisor == 0 for divisor in range(2, isqrt(prime) + 1)):
                raise ValueError(f"{prime} is not prime")
            if prime <= previous_prime:
                raise ValueError("valuation coordinates must be distinct and ascending")
            previous_prime = prime
        object.__setattr__(self, "coordinates", normalised)

    def __iter__(self):
        return iter(self.coordinates)


def valuation_vector(factorisation: Iterable[tuple[int, int]]) -> ValuationVector:
    """Convert a canonical factorisation to a sparse valuation vector."""
    pairs = tuple(factorisation)
    previous_prime = 0
    for pair in pairs:
        if (
            not isinstance(pair, tuple)
            or len(pair) != 2
            or isinstance(pair[0], bool)
            or isinstance(pair[1], bool)
            or not isinstance(pair[0], int)
            or not isinstance(pair[1], int)
        ):
            raise TypeError("factorisation pairs must be (prime, exponent) integer tuples")
        prime, exponent = pair
        if prime <= 1:
            raise ValueError("prime factors must be greater than 1")
        if exponent < 1:
            raise ValueError("exponents must be positive")
        if prime <= previous_prime:
            raise ValueError("factorisation factors must be distinct and ascending")
        previous_prime = prime
    return ValuationVector(pairs)


def _coordinate_deltas(
    left: ValuationVector, right: ValuationVector
) -> dict[int, int]:
    left_values = dict(left.coordinates)
    right_values = dict(right.coordinates)
    deltas: dict[int, int] = {}
    for prime in left_values.keys() | right_values.keys():
        deltas[prime] = left_values.get(prime, 0) - right_values.get(prime, 0)
    return deltas


def l1_distance(left: ValuationVector, right: ValuationVector) -> int:
    """Return the L1 distance between two valuation vectors."""
    return sum(abs(delta) for delta in _coordinate_deltas(left, right).values())


def l2_squared_distance(left: ValuationVector, right: ValuationVector) -> int:
    """Return the squared L2 distance as exact integer arithmetic."""
    return sum(delta * delta for delta in _coordinate_deltas(left, right).values())


def l2_distance(left: ValuationVector, right: ValuationVector) -> float:
    """Return the floating-point Euclidean distance."""
    return sqrt(l2_squared_distance(left, right))


def linfinity_distance(left: ValuationVector, right: ValuationVector) -> int:
    """Return the L-infinity distance between two valuation vectors."""
    deltas = _coordinate_deltas(left, right)
    return max((abs(delta) for delta in deltas.values()), default=0)


def l1_norm(vector: ValuationVector) -> int:
    """Return the L1 norm of a valuation vector."""
    return sum(exponent for _, exponent in vector.coordinates)


def l2_squared_norm(vector: ValuationVector) -> int:
    """Return the squared L2 norm as exact integer arithmetic."""
    return sum(exponent * exponent for _, exponent in vector.coordinates)


def l2_norm(vector: ValuationVector) -> float:
    """Return the floating-point L2 norm."""
    return sqrt(l2_squared_norm(vector))


def linfinity_norm(vector: ValuationVector) -> int:
    """Return the L-infinity norm of a valuation vector."""
    return max((exponent for _, exponent in vector.coordinates), default=0)


def squared_shell_rank(
    n: int | ValuationVector | tuple,
    table: object | None = None,
) -> int:
    """Return S2(n), accepting a valuation vector or positive integer."""
    if isinstance(n, ValuationVector):
        return sum(exponent * exponent for _, exponent in n.coordinates)
    if isinstance(n, tuple):
        vector = valuation_vector(n)
        return sum(exponent * exponent for _, exponent in vector.coordinates)
    if isinstance(n, bool) or not isinstance(n, int):
        raise TypeError("n must be an integer, factorisation, or ValuationVector")
    if table is not None:
        from .factorisation import _require_positive_integer

        n = _require_positive_integer(n)
        factorisation = table.factorise(n)  # type: ignore[attr-defined]
        vector = valuation_vector(factorisation)
        return sum(exponent * exponent for _, exponent in vector.coordinates)

    from .factorisation import SPFTable, _require_positive_integer

    n = _require_positive_integer(n)
    table = SPFTable(n)
    vector = valuation_vector(table.factorise(n))
    return sum(exponent * exponent for _, exponent in vector.coordinates)
