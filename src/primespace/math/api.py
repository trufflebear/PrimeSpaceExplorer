"""Reusable number-theory operations built on the PrimeSpace core."""

from collections.abc import Iterator
from math import gcd as _gcd
from math import lcm as _lcm
from math import prod

from primespace.core import SPFTable, ValuationVector, squared_shell_rank, valuation_vector
from primespace.core.factorisation import _require_positive_integer


def gcd(left: int, right: int) -> int:
    """Return the greatest common divisor of two integers."""
    return _gcd(left, right)


def lcm(left: int, right: int) -> int:
    """Return the least common multiple of two integers."""
    return _lcm(left, right)


class MathContext:
    """Reusable arithmetic services and factorisation cache for descriptors.

    The SPF table grows on demand. A context may be shared across many
    descriptor calculations to avoid repeating sieve construction and
    factorisation.
    """

    def __init__(self, maximum: int = 1) -> None:
        maximum = _require_positive_integer(maximum, "maximum")
        self._table = SPFTable(maximum)
        self._factorisations: dict[int, tuple[tuple[int, int], ...]] = {}

    def clear_cache(self) -> None:
        """Release per-integer factorisations after a caller finishes a batch."""
        self._factorisations.clear()

    def _ensure_coverage(self, n: int) -> None:
        n = _require_positive_integer(n)
        if n > self._table.maximum:
            self._table.extend(max(n, max(2, self._table.maximum * 2)))

    def factorisation(self, n: int) -> tuple[tuple[int, int], ...]:
        """Return canonical prime/exponent pairs for a positive integer."""
        n = _require_positive_integer(n)
        self._ensure_coverage(n)
        if n not in self._factorisations:
            self._factorisations[n] = self._table.factorise(n)
        return self._factorisations[n]

    def is_prime(self, n: int) -> bool:
        """Return whether n is prime."""
        n = _require_positive_integer(n)
        self._ensure_coverage(n)
        return self._table.is_prime(n)

    def next_prime(self, n: int) -> int:
        """Return the least prime strictly greater than n."""
        n = _require_positive_integer(n)
        candidate = n + 1
        while not self.is_prime(candidate):
            candidate += 1
        return candidate

    def previous_prime(self, n: int) -> int | None:
        """Return the greatest prime strictly less than n, or None."""
        n = _require_positive_integer(n)
        for candidate in range(n - 1, 1, -1):
            if self.is_prime(candidate):
                return candidate
        return None

    def primes_in_range(self, start: int, end: int) -> Iterator[int]:
        """Yield primes in the inclusive finite interval [start, end]."""
        start = _require_positive_integer(start, "start")
        end = _require_positive_integer(end, "end")
        if end < start:
            return
        self._ensure_coverage(end)
        for n in range(max(start, 2), end + 1):
            if self._table.is_prime(n):
                yield n

    def prime_count(self, n: int) -> int:
        """Return the number of primes less than or equal to n."""
        n = _require_positive_integer(n)
        return sum(1 for _ in self.primes_in_range(2, n))

    def prime_factors(
        self, n: int, *, with_multiplicity: bool = True
    ) -> tuple[int, ...]:
        """Return prime factors, optionally repeating them by multiplicity."""
        factors = self.factorisation(n)
        if with_multiplicity:
            return tuple(prime for prime, exponent in factors for _ in range(exponent))
        return tuple(prime for prime, _ in factors)

    def distinct_prime_factors(self, n: int) -> tuple[int, ...]:
        """Return each distinct prime factor in ascending order."""
        return self.prime_factors(n, with_multiplicity=False)

    def prime_factors_with_multiplicity(self, n: int) -> tuple[int, ...]:
        """Return prime factors repeated according to their exponents."""
        return self.prime_factors(n, with_multiplicity=True)

    def largest_prime_factor(self, n: int) -> int | None:
        """Return the largest prime factor, or None for n=1."""
        factors = self.factorisation(n)
        return factors[-1][0] if factors else None

    def smallest_prime_factor(self, n: int) -> int | None:
        """Return the smallest prime factor, or None for n=1."""
        factors = self.factorisation(n)
        return factors[0][0] if factors else None

    def radical(self, n: int) -> int:
        """Return the product of the distinct prime factors; rad(1)=1."""
        return prod(self.prime_factors(n, with_multiplicity=False), start=1)

    def sum_prime_factors(self, n: int, *, distinct: bool = False) -> int:
        """Sum prime factors, with multiplicity by default."""
        return sum(self.prime_factors(n, with_multiplicity=not distinct))

    def product_prime_factors(self, n: int, *, distinct: bool = False) -> int:
        """Multiply prime factors, with multiplicity by default."""
        return prod(self.prime_factors(n, with_multiplicity=not distinct), start=1)

    def divisors(self, n: int) -> tuple[int, ...]:
        """Return all positive divisors in ascending order."""
        divisors = [1]
        for prime, exponent in self.factorisation(n):
            powers = []
            power = 1
            for _ in range(exponent + 1):
                powers.append(power)
                power *= prime
            divisors = [divisor * factor for divisor in divisors for factor in powers]
        return tuple(sorted(divisors))

    def proper_divisors(self, n: int) -> tuple[int, ...]:
        """Return positive divisors strictly smaller than n."""
        return self.divisors(n)[:-1]

    def divisor_count(self, n: int) -> int:
        """Return the number of positive divisors."""
        return prod(
            (exponent + 1 for _, exponent in self.factorisation(n)), start=1
        )

    def sum_divisors(self, n: int) -> int:
        """Return the sum of all positive divisors."""
        return prod(
            (
                (prime ** (exponent + 1) - 1) // (prime - 1)
                for prime, exponent in self.factorisation(n)
            ),
            start=1,
        )

    def valuation(self, n: int, prime: int) -> int:
        """Return v_prime(n); prime must itself be prime."""
        n = _require_positive_integer(n)
        prime = _require_positive_integer(prime, "prime")
        self._ensure_coverage(max(n, prime))
        if not self._table.is_prime(prime):
            raise ValueError("prime must be prime")
        return dict(self.factorisation(n)).get(prime, 0)

    def valuation_vector(self, n: int) -> ValuationVector:
        """Return the sparse valuation vector of n."""
        return valuation_vector(self.factorisation(n))

    def support(self, n: int) -> tuple[int, ...]:
        """Return the finite prime support of n."""
        return tuple(prime for prime, _ in self.factorisation(n))

    def squared_shell_rank(self, n: int) -> int:
        """Return S2(n) using exact integer arithmetic."""
        return squared_shell_rank(self.factorisation(n))

    def mobius(self, n: int) -> int:
        """Return the Möbius function μ(n)."""
        factors = self.factorisation(n)
        if any(exponent > 1 for _, exponent in factors):
            return 0
        return -1 if len(factors) % 2 else 1

    def euler_totient(self, n: int) -> int:
        """Return Euler's totient φ(n)."""
        result = n
        for prime, _ in self.factorisation(n):
            result = (result // prime) * (prime - 1)
        return result

    @staticmethod
    def residue_class(n: int, modulus: int) -> int:
        """Return the canonical residue n mod modulus."""
        n = _require_positive_integer(n)
        modulus = _require_positive_integer(modulus, "modulus")
        return n % modulus
