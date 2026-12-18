"""Example categorical descriptor built from canonical factorisation."""

from primespace.descriptors import Descriptor, OutputType


def _factorisation_shape(n, math_api, parameters):
    factors = math_api.factorisation(n)
    if not factors:
        return "unit"
    if len(factors) == 1:
        return "prime" if factors[0][1] == 1 else "prime_power"
    return "composite"


DESCRIPTORS = (
    Descriptor(
        id="example.factorisation-shape",
        name="Factorisation shape",
        description="Categorises an integer by its canonical prime factorisation.",
        version="1.0.0",
        output_type=OutputType.CATEGORICAL,
        csv_column="factorisation_shape",
        calculate=_factorisation_shape,
        dependencies=("factorisation",),
    ),
)
