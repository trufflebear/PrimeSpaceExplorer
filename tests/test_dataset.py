import csv
import json
import math
import subprocess
import sys
from pathlib import Path

from primespace.descriptors import (
    DEFAULT_DESCRIPTOR_IDS,
    Descriptor,
    DescriptorRegistry,
    OutputType,
    create_registry,
    metadata_path_for,
    read_dataset_metadata,
)
from primespace.core import SPFTable, squared_shell_rank
from scripts.generate_dataset import generate_dataset
from scripts.generate_dataset import _parse_parameter
from primespace.calculations import CalculationService
from primespace.landscape.dataset import DatasetReader

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATASET_PATH = PROJECT_ROOT / "data" / "integers.csv"
EXPECTED_COLUMNS = [
    "n",
    "factorisation",
    "omega",
    "Omega",
    "max_exponent",
    "S2",
    "radical",
    "tau",
    "largest_prime",
    "smallest_prime",
]


def read_dataset(
    path: Path, expected_columns: list[str] = EXPECTED_COLUMNS
) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as dataset_file:
        reader = csv.DictReader(dataset_file)
        assert reader.fieldnames == expected_columns
        return list(reader)


def test_dataset_rows_and_integer_range():
    rows = read_dataset(DATASET_PATH)
    integers = [int(row["n"]) for row in rows]

    assert len(rows) == 100
    assert integers == list(range(1, 101))
    assert len(set(integers)) == 100


def test_every_dataset_row_matches_mathematical_core():
    rows = read_dataset(DATASET_PATH)
    table = SPFTable(100)

    for row in rows:
        n = int(row["n"])
        factors = table.factorise(n)
        assert json.loads(row["factorisation"]) == [list(pair) for pair in factors]
        assert int(row["omega"]) == len(factors)
        assert int(row["Omega"]) == sum(exponent for _, exponent in factors)
        assert int(row["max_exponent"]) == max(
            (exponent for _, exponent in factors), default=0
        )
        assert int(row["S2"]) == squared_shell_rank(factors)
        assert int(row["radical"]) == math.prod(
            (prime for prime, _ in factors), start=1
        )
        assert int(row["tau"]) == math.prod(
            (exponent + 1 for _, exponent in factors), start=1
        )
        if factors:
            assert int(row["largest_prime"]) == factors[-1][0]
            assert int(row["smallest_prime"]) == factors[0][0]
        else:
            assert row["factorisation"] == "[]"
            assert row["omega"] == "0"
            assert row["Omega"] == "0"
            assert row["max_exponent"] == "0"
            assert row["S2"] == "0"
            assert row["radical"] == "1"
            assert row["tau"] == "1"
            assert row["largest_prime"] == "null"
            assert row["smallest_prime"] == "null"


def test_generation_script_reproduces_dataset(tmp_path):
    generated_path = tmp_path / "integers.csv"
    subprocess.run(
        [
            sys.executable,
            str(PROJECT_ROOT / "scripts" / "generate_dataset.py"),
            "--output",
            str(generated_path),
            "--store",
            str(tmp_path / "calculations.sqlite3"),
        ],
        cwd=PROJECT_ROOT,
        check=True,
    )

    assert generated_path.read_bytes() == DATASET_PATH.read_bytes()
    assert metadata_path_for(generated_path).read_bytes() == metadata_path_for(
        DATASET_PATH
    ).read_bytes()


def test_generator_uses_registry_for_selected_community_descriptor(tmp_path):
    extension_directory = tmp_path / "extensions"
    extension_directory.mkdir()
    (extension_directory / "multiple.py").write_text(
        "from primespace.descriptors import Descriptor, OutputType\n"
        "DESCRIPTORS = (Descriptor(\n"
        "    id='test.multiple', name='Multiple', description='n modulo m',\n"
        "    version='1.0.0', output_type=OutputType.INTEGER,\n"
        "    csv_column='multiple', calculate=lambda n, api, params: "
        "n % params['modulus'], parameters={'modulus': 3},\n"
        "),)\n",
        encoding="utf-8",
    )
    registry = create_registry(extension_directory)
    output_path = tmp_path / "selected.csv"
    metadata = generate_dataset(
        output_path,
        start=2,
        end=5,
        descriptor_ids=("test.multiple",),
        registry=registry,
        parameter_overrides={"test.multiple": {"modulus": 2}},
        store_path=tmp_path / "calculations.sqlite3",
    )

    rows = read_dataset(output_path, ["n", "factorisation", "multiple"])
    assert rows[0]["multiple"] == "0"
    assert rows[-1]["multiple"] == "1"
    assert int(rows[0]["n"]) == 2
    assert metadata["range"] == {"start": 2, "end": 5}
    assert metadata["descriptors"] == [
        {
            "id": "test.multiple",
            "version": "1.0.0",
            "calculation_identity": "test.multiple@1.0.0",
            "csv_column": "multiple",
            "parameters": {"modulus": 2},
        }
    ]


def test_cli_parameter_syntax_supports_dotted_descriptor_ids():
    assert _parse_parameter("community.residue.modulus=11") == (
        "community.residue",
        "modulus",
        11,
    )


def test_metadata_distinguishes_installed_and_calculated_descriptors(tmp_path):
    output_path = tmp_path / "metadata-test.csv"
    generate_dataset(
        output_path,
        end=3,
        store_path=tmp_path / "calculations.sqlite3",
    )
    metadata = read_dataset_metadata(metadata_path_for(output_path))
    registry = create_registry(PROJECT_ROOT / "extensions")
    statuses = {status["id"]: status for status in registry.dataset_status(metadata)}

    assert statuses["prime.omega"]["calculated"] is True
    assert statuses["prime.omega"]["version_matches"] is True
    assert statuses["example.factorisation-shape"]["installed"] is True
    assert statuses["example.factorisation-shape"]["calculated"] is False
    metadata["descriptors"].append(
        {
            "id": "removed.extension",
            "version": "1.0.0",
            "csv_column": "removed_value",
            "parameters": {},
        }
    )
    statuses = {status["id"]: status for status in registry.dataset_status(metadata)}
    assert statuses["removed.extension"]["installed"] is False
    assert statuses["removed.extension"]["calculated"] is True


def test_overlapping_dataset_generation_reuses_persisted_calculations(tmp_path):
    calls = []

    def calculate(n, math_api, parameters):
        calls.append(n)
        return n * 3

    descriptor = Descriptor(
        id="test.triple",
        name="Triple",
        description="Three times the integer.",
        version="1.0.0",
        output_type=OutputType.INTEGER,
        csv_column="triple",
        calculate=calculate,
    )
    registry = DescriptorRegistry()
    registry.register(descriptor)
    service = CalculationService(tmp_path / "calculations.sqlite3")
    try:
        generate_dataset(
            tmp_path / "first.csv",
            start=1,
            end=5,
            descriptor_ids=("test.triple",),
            registry=registry,
            calculation_service=service,
        )
        generate_dataset(
            tmp_path / "second.csv",
            start=3,
            end=7,
            descriptor_ids=("test.triple",),
            registry=registry,
            calculation_service=service,
        )
        assert calls == list(range(1, 8))
        assert service.store.count() == 7
        assert service.stats().cache_hits == 3
        assert service.stats().cache_misses == 7
    finally:
        service.close()


def test_real_csv_values_that_are_integers_remain_exact(tmp_path):
    exact_integer = 10**80
    descriptor = Descriptor(
        id="test.large-real-integer",
        name="Large real-valued integer",
        description="A real descriptor that returns an exact integer value.",
        version="1.0.0",
        output_type=OutputType.REAL,
        csv_column="large_real_integer",
        calculate=lambda n, math_api, parameters: exact_integer,
    )
    registry = DescriptorRegistry()
    registry.register(descriptor)
    output_path = tmp_path / "large-real.csv"
    generate_dataset(
        output_path,
        end=1,
        descriptor_ids=(descriptor.id,),
        registry=registry,
        store_path=tmp_path / "calculations.sqlite3",
    )

    reader = DatasetReader(output_path, registry)
    value = reader.read_viewport(1, 1, (descriptor.id,))[1][
        descriptor.csv_column
    ]
    assert value == exact_integer
    assert isinstance(value, int)
