import pytest

from primespace.core import RangeError, SPFTable, factorise, reconstruct


@pytest.fixture
def table():
    return SPFTable(20_000)


@pytest.mark.parametrize(
    ("n", "expected"),
    [
        (1, ()),
        (2, ((2, 1),)),
        (12, ((2, 2), (3, 1))),
        (360, ((2, 3), (3, 2), (5, 1))),
        (1024, ((2, 10),)),
        (9973, ((9973, 1),)),
    ],
)
def test_canonical_factorisation(table, n, expected):
    assert factorise(table, n) == expected
    assert reconstruct(factorise(table, n)) == n


@pytest.mark.parametrize("n", [2, 3, 5, 97, 9973, 19997])
def test_prime_generation(table, n):
    assert table.is_prime(n)
    assert table.smallest_prime_factor(n) == n


@pytest.mark.parametrize("n", [1, 4, 12, 360, 19999])
def test_composites_or_one_are_not_reported_as_prime(table, n):
    assert not table.is_prime(n)


@pytest.mark.parametrize("n", [0, -1, True, 1.5, "12", None])
def test_invalid_factorisation_input(table, n):
    with pytest.raises((TypeError, ValueError)):
        table.factorise(n)


def test_factorisation_fails_above_table_maximum():
    table = SPFTable(100)
    with pytest.raises(RangeError) as error:
        table.factorise(101)
    assert error.value.n == 101
    assert error.value.maximum == 100


def test_table_can_be_extended():
    table = SPFTable(100)
    table.extend(200)
    assert table.maximum == 200
    assert table.factorise(196) == ((2, 2), (7, 2))
    assert table.is_prime(199)


def test_reconstructs_empty_factorisation():
    assert reconstruct(()) == 1


@pytest.mark.parametrize(
    "factorisation",
    [
        ((6, 1),),
        ((3, 1), (2, 1)),
        ((2, 0),),
        ((2, -1),),
        ((2, 1), (2, 1)),
    ],
)
def test_invalid_factorisation_is_rejected(factorisation):
    with pytest.raises((TypeError, ValueError)):
        reconstruct(factorisation)


def test_all_factors_are_prime_and_reconstruct_range(table):
    for n in range(1, 10_001):
        factorisation = table.factorise(n)
        assert [prime for prime, _ in factorisation] == sorted(
            prime for prime, _ in factorisation
        )
        assert all(exponent > 0 for _, exponent in factorisation)
        assert reconstruct(factorisation) == n
