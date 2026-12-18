"""Example descriptor combining factorisation geometry for successors."""

from primespace.descriptors import Descriptor, OutputType
from primespace.math import l2_distance


def _successor_distance(n, math_api, parameters):
    current = math_api.valuation_vector(n)
    successor = math_api.valuation_vector(n + 1)
    return l2_distance(current, successor)


DESCRIPTORS = (
    Descriptor(
        id="example.successor-l2-distance",
        name="Successor L2 distance",
        description="Euclidean distance between X(n) and X(n+1).",
        version="1.0.0",
        output_type=OutputType.REAL,
        csv_column="successor_l2_distance",
        calculate=_successor_distance,
        dependencies=("valuation-vector", "l2-distance"),
    ),
)
