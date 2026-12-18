import pytest

from primespace.math import MathContext, gcd, lcm
from primespace.math import (
    l1_norm,
    l2_norm,
    l2_squared_norm,
    linfinity_norm,
)


@pytest.fixture
def api():
    return MathContext()


def test_prime_arithmetic():
    api = MathContext(30)
    assert not api.is_prime(1)
    assert api.is_prime(2)
    assert not api.is_prime(21)
    assert api.next_prime(97) == 101
    assert api.previous_prime(97) == 89
    assert api.previous_prime(2) is None
    assert tuple(api.primes_in_range(1, 30)) == (2, 3, 5, 7, 11, 13, 17, 19, 23, 29)
    assert api.prime_count(100) == 25


def test_prime_factor_helpers(api):
    assert api.prime_factors(360) == (2, 2, 2, 3, 3, 5)
    assert api.prime_factors(360, with_multiplicity=False) == (2, 3, 5)
    assert api.prime_factors_with_multiplicity(360) == (2, 2, 2, 3, 3, 5)
    assert api.distinct_prime_factors(360) == (2, 3, 5)
    assert api.largest_prime_factor(360) == 5
    assert api.smallest_prime_factor(360) == 2
    assert api.largest_prime_factor(1) is None
    assert api.smallest_prime_factor(1) is None
    assert api.radical(360) == 30
    assert api.sum_prime_factors(360) == 17
    assert api.sum_prime_factors(360, distinct=True) == 10
    assert api.product_prime_factors(360) == 360
    assert api.product_prime_factors(360, distinct=True) == 30
    assert api.radical(1) == 1


def test_divisor_functions():
    api = MathContext()
    assert api.divisors(12) == (1, 2, 3, 4, 6, 12)
    assert api.proper_divisors(12) == (1, 2, 3, 4, 6)
    assert api.divisor_count(12) == 6
    assert api.sum_divisors(12) == 28
    assert api.divisors(1) == (1,)
    assert api.proper_divisors(1) == ()
    assert api.divisor_count(1) == 1
    assert api.sum_divisors(1) == 1


def test_valuation_and_geometry_operations():
    api = MathContext()
    assert api.valuation(360, 2) == 3
    assert api.valuation(360, 7) == 0
    assert api.valuation_vector(360).coordinates == ((2, 3), (3, 2), (5, 1))
    assert api.support(360) == (2, 3, 5)
    assert api.squared_shell_rank(360) == 14
    vector = api.valuation_vector(360)
    assert l1_norm(vector) == 6
    assert l2_squared_norm(vector) == 14
    assert l2_norm(vector) == pytest.approx(14**0.5)
    assert linfinity_norm(vector) == 3
    with pytest.raises(ValueError):
        api.valuation(360, 4)


def test_number_theory_operations():
    api = MathContext()
    assert gcd(84, 30) == 6
    assert lcm(84, 30) == 420
    assert api.mobius(1) == 1
    assert api.mobius(30) == -1
    assert api.mobius(6) == 1
    assert api.mobius(12) == 0
    assert api.euler_totient(1) == 1
    assert api.euler_totient(9) == 6
    assert api.residue_class(14, 5) == 4
    with pytest.raises(ValueError):
        api.residue_class(14, 0)
