"""Prime factorisation using a smallest-prime-factor table."""

from collections.abc import Iterable
from math import isqrt

FactorPair = tuple[int, int]
Factorisation = tuple[FactorPair, ...]


def _require_positive_integer(value: object, name: str = "n") -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer")
    if value < 1:
        raise ValueError(f"{name} must be positive")
    return value


class SPFTable:
    """An extendable table of smallest prime factors."""

    def __init__(self, maximum: int) -> None:
        maximum = _require_positive_integer(maximum, "maximum")
        self.maximum = maximum
        self._spf = [0] * (maximum + 1)
        self._primes: list[int] = []
        self._spf[1] = 1
        self._build_range(2, maximum)

    def _build_range(self, start: int, end: int) -> None:
        for integer in range(start, end + 1):
            if self._spf[integer] == 0:
                self._spf[integer] = integer
                self._primes.append(integer)
            for prime in self._primes:
                product = integer * prime
                if prime > self._spf[integer] or product > end:
                    break
                self._spf[product] = prime

    def extend(self, maximum: int) -> None:
        """Extend the table through maximum, retaining existing coverage."""
        maximum = _require_positive_integer(maximum, "maximum")
        if maximum < self.maximum:
            return
        if maximum == self.maximum:
            return
        self.maximum = maximum
        self._spf = [0] * (maximum + 1)
        self._primes = []
        self._spf[1] = 1
        self._build_range(2, maximum)

    def smallest_prime_factor(self, n: int) -> int:
        n = _require_positive_integer(n)
        if n > self.maximum:
            raise RangeError(n, self.maximum)
        if n == 1:
            return 1
        return self._spf[n]

    def is_prime(self, n: int) -> bool:
        n = _require_positive_integer(n)
        if n > self.maximum:
            raise RangeError(n, self.maximum)
        return n > 1 and self._spf[n] == n

    def factorise(self, n: int) -> Factorisation:
        n = _require_positive_integer(n)
        if n > self.maximum:
            raise RangeError(n, self.maximum)
        if n == 1:
            return ()

        factors: list[FactorPair] = []
        remaining = n
        while remaining > 1:
            prime = self._spf[remaining]
            exponent = 0
            while remaining % prime == 0:
                remaining //= prime
                exponent += 1
            factors.append((prime, exponent))
        return tuple(factors)


class RangeError(ValueError):
    def __init__(self, n: int, maximum: int) -> None:
        super().__init__(f"{n} exceeds the SPF table maximum of {maximum}")
        self.n = n
        self.maximum = maximum


def factorise(table: SPFTable, n: int) -> Factorisation:
    """Return the canonical factorisation of a positive integer."""
    return table.factorise(n)


def reconstruct(factorisation: Iterable[FactorPair]) -> int:
    """Reconstruct an integer from canonical prime/exponent pairs."""
    result = 1
    previous_prime = 0
    for pair in factorisation:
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
        if any(prime % divisor == 0 for divisor in range(2, isqrt(prime) + 1)):
            raise ValueError(f"{prime} is not prime")
        previous_prime = prime
        result *= prime**exponent
    return result
