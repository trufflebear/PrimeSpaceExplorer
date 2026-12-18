"""Public, reusable mathematics API for PrimeSpace descriptors."""

from .api import MathContext, gcd, lcm
from primespace.core import (
    RangeError,
    SPFTable,
    ValuationVector,
    l1_distance,
    l1_norm,
    l2_distance,
    l2_norm,
    l2_squared_distance,
    l2_squared_norm,
    linfinity_distance,
    linfinity_norm,
    reconstruct,
    squared_shell_rank,
    valuation_vector,
)

__all__ = [
    "MathContext",
    "RangeError",
    "SPFTable",
    "ValuationVector",
    "gcd",
    "l1_distance",
    "l1_norm",
    "l2_distance",
    "l2_norm",
    "l2_squared_distance",
    "l2_squared_norm",
    "lcm",
    "linfinity_distance",
    "linfinity_norm",
    "reconstruct",
    "squared_shell_rank",
    "valuation_vector",
]
