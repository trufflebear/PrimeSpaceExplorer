import math
from dataclasses import FrozenInstanceError

import pytest

from primespace.core import (
    SPFTable,
    ValuationVector,
    l1_distance,
    l2_distance,
    l2_squared_distance,
    linfinity_distance,
    squared_shell_rank,
    valuation_vector,
)


@pytest.fixture
def table():
    return SPFTable(20_000)


def test_sparse_valuation_vector_360():
    vector = valuation_vector(((2, 3), (3, 2), (5, 1)))
    assert vector.coordinates == ((2, 3), (3, 2), (5, 1))


def test_valuation_vector_of_one_is_empty():
    assert valuation_vector(()).coordinates == ()


def test_valuation_vector_is_immutable():
    vector = valuation_vector(((2, 2),))
    with pytest.raises(FrozenInstanceError):
        vector.coordinates = ((3, 1),)


@pytest.mark.parametrize(
    "coordinates",
    [
        ((4, 1),),
        ((2, 0),),
        ((2, -1),),
        ((3, 1), (2, 1)),
        ((2, 1), (2, 1)),
        ((2, 1.5),),
    ],
)
def test_invalid_valuation_vector(coordinates):
    with pytest.raises((TypeError, ValueError)):
        ValuationVector(coordinates)


@pytest.mark.parametrize(
    ("n", "expected"),
    [
        (1, 0),
        (12, 5),
        (360, 14),
        (1024, 100),
    ],
)
def test_squared_shell_rank(table, n, expected):
    assert squared_shell_rank(n, table) == expected


def test_distance_measures():
    left = valuation_vector(((2, 3), (3, 1)))
    right = valuation_vector(((2, 1), (5, 2)))

    assert l1_distance(left, right) == 5
    assert l2_squared_distance(left, right) == 9
    assert l2_distance(left, right) == 3.0
    assert linfinity_distance(left, right) == 2


def test_empty_valuation_vectors_have_zero_distances():
    empty = ValuationVector()
    assert l1_distance(empty, empty) == 0
    assert l2_squared_distance(empty, empty) == 0
    assert l2_distance(empty, empty) == 0.0
    assert linfinity_distance(empty, empty) == 0


def test_consecutive_integer_s2_identity(table):
    for n in range(1, 10_000):
        left = valuation_vector(table.factorise(n))
        right = valuation_vector(table.factorise(n + 1))
        assert l2_squared_distance(left, right) == (
            squared_shell_rank(n, table) + squared_shell_rank(n + 1, table)
        )


def test_l2_distance_matches_sqrt_of_exact_squared_distance():
    left = valuation_vector(((2, 2), (7, 1)))
    right = valuation_vector(((2, 1), (3, 1)))
    squared = l2_squared_distance(left, right)
    assert l2_distance(left, right) == math.sqrt(squared)
