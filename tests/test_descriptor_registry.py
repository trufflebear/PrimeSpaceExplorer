from pathlib import Path

import pytest

from primespace.descriptors import (
    Descriptor,
    DescriptorRegistry,
    DescriptorResultError,
    DescriptorValidationError,
    OutputType,
    create_registry,
)
from primespace.math import MathContext


def make_descriptor(
    descriptor_id="test.value",
    column="test_value",
    output_type=OutputType.INTEGER,
    calculate=lambda n, math_api, parameters: n,
    parameters=None,
):
    return Descriptor(
        id=descriptor_id,
        name="Test value",
        description="A test descriptor.",
        version="1.0.0",
        output_type=output_type,
        csv_column=column,
        calculate=calculate,
        parameters=parameters or {},
    )


def test_builtin_registry_lookup_and_stable_ids():
    registry = create_registry()
    assert registry.get("prime.omega").csv_column == "omega"
    assert registry.get("prime.big-omega").csv_column == "Omega"
    assert "prime.s2" in registry


def test_builtin_descriptors_match_known_values():
    registry = create_registry()
    api = MathContext()
    known_values = {
        "prime.omega": (360, 3),
        "prime.big-omega": (360, 6),
        "prime.max-exponent": (360, 3),
        "prime.s2": (360, 14),
        "prime.radical": (360, 30),
        "prime.tau": (360, 24),
        "prime.largest-prime-factor": (360, 5),
        "prime.smallest-prime-factor": (360, 2),
        "prime.indicator": (13, True),
        "prime.square-free": (1, True),
        "prime.mobius": (30, -1),
        "prime.euler-totient": (9, 6),
    }

    for descriptor_id, (n, expected) in known_values.items():
        assert registry.get(descriptor_id).compute(n, api) == expected

    assert registry.get("prime.indicator").compute(1, api) is False
    assert registry.get("prime.square-free").compute(12, api) is False
    assert registry.get("prime.mobius").compute(12, api) == 0
    assert registry.get("prime.largest-prime-factor").compute(1, api) is None


def test_duplicate_ids_and_columns_are_rejected():
    registry = DescriptorRegistry()
    descriptor = make_descriptor()
    registry.register(descriptor)
    with pytest.raises(DescriptorValidationError, match="duplicate descriptor id"):
        registry.register(descriptor)
    with pytest.raises(DescriptorValidationError, match="CSV column"):
        registry.register(make_descriptor("test.other", "test_value"))


@pytest.mark.parametrize(
    "descriptor",
    [
        make_descriptor(descriptor_id="Bad.ID"),
        make_descriptor(column="not-valid"),
        make_descriptor(output_type="integer"),
        make_descriptor(calculate=None),
        make_descriptor(calculate=lambda n: n),
        Descriptor(
            id="test.bad-name",
            name="Bad",
            description="Bad parameter name.",
            version="1",
            output_type=OutputType.INTEGER,
            csv_column="bad_name",
            calculate=lambda n, math_api, parameters: n,
            parameters={"has.dot": 1},
        ),
        Descriptor(
            id="test.bad-parameter",
            name="Bad",
            description="Bad parameter.",
            version="1",
            output_type=OutputType.INTEGER,
            csv_column="bad_parameter",
            calculate=lambda n, math_api, parameters: n,
            parameters={"object": object()},
        ),
    ],
)
def test_invalid_metadata_is_rejected(descriptor):
    with pytest.raises(DescriptorValidationError):
        DescriptorRegistry().register(descriptor)


@pytest.mark.parametrize(
    ("output_type", "calculate", "expected"),
    [
        (OutputType.INTEGER, lambda n, api, params: 7, 7),
        (OutputType.REAL, lambda n, api, params: 1.25, 1.25),
        (OutputType.BOOLEAN, lambda n, api, params: True, True),
        (OutputType.CATEGORICAL, lambda n, api, params: "prime", "prime"),
        (OutputType.INTEGER, lambda n, api, params: None, None),
    ],
)
def test_supported_descriptor_output_types(output_type, calculate, expected):
    descriptor = make_descriptor(output_type=output_type, calculate=calculate)
    assert descriptor.compute(1, MathContext()) == expected


@pytest.mark.parametrize(
    ("output_type", "calculate"),
    [
        (OutputType.INTEGER, lambda n, api, params: True),
        (OutputType.REAL, lambda n, api, params: float("nan")),
        (OutputType.BOOLEAN, lambda n, api, params: 1),
        (OutputType.CATEGORICAL, lambda n, api, params: 1),
    ],
)
def test_invalid_calculation_results_are_reported(output_type, calculate):
    descriptor = make_descriptor(output_type=output_type, calculate=calculate)
    with pytest.raises(DescriptorResultError, match="descriptor test.value returned"):
        descriptor.compute(1, MathContext())


def test_declared_parameters_are_defaulted_and_validated():
    descriptor = make_descriptor(
        calculate=lambda n, api, params: n % params["modulus"],
        parameters={"modulus": 3},
    )
    assert descriptor.compute(8, MathContext()) == 2
    assert descriptor.compute(8, MathContext(), {"modulus": 5}) == 3
    with pytest.raises(DescriptorValidationError, match="unknown parameters"):
        descriptor.compute(8, MathContext(), {"base": 3})
    with pytest.raises(ValueError, match="must be positive"):
        descriptor.compute(0, MathContext())


def test_example_extensions_are_discovered_and_calculate():
    project_root = Path(__file__).resolve().parents[1]
    registry = create_registry(project_root / "extensions")
    assert registry.get("example.factorisation-shape").compute(
        1, MathContext()
    ) == "unit"
    assert registry.get("example.factorisation-shape").compute(
        49, MathContext()
    ) == "prime_power"
    assert registry.get("example.successor-l2-distance").compute(
        1, MathContext()
    ) == 1.0


def test_invalid_extension_is_reported(tmp_path):
    (tmp_path / "broken.py").write_text("VALUE = 1\n", encoding="utf-8")
    with pytest.raises(DescriptorValidationError, match="must declare DESCRIPTORS"):
        create_registry(tmp_path)
