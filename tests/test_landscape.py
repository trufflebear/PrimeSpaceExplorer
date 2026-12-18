import csv
import subprocess
import sys
from pathlib import Path

import pytest

from primespace.calculations import CalculationService
from primespace.descriptors import Descriptor, OutputType, create_registry
from primespace.landscape.dataset import (
    DatasetError,
    DatasetReader,
    MissingDescriptorData,
)
from primespace.landscape.inspector import build_inspector_data
from primespace.landscape.model import (
    IntegerViewport,
    NumericScale,
    build_band_grid,
    normalise_numeric_values,
    row_count_for_range,
)
from primespace.landscape.render import build_landscape_figure
from primespace.math import MathContext

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEMO_DATASET = PROJECT_ROOT / "data" / "integers_1_1000.csv"
DEFAULT_BANDS = ("prime.s2", "prime.big-omega", "prime.omega")


def test_row_major_integer_mapping_for_arbitrary_start():
    viewport = IntegerViewport(start=37, columns=4, rows=3)

    assert viewport.end == 48
    assert viewport.integer_at(0, 0) == 37
    assert viewport.integer_at(0, 3) == 40
    assert viewport.integer_at(1, 0) == 41
    assert viewport.integer_at(2, 3) == 48
    assert viewport.cell_for(45) == (2, 0)
    assert viewport.contains(37)
    assert not viewport.contains(49)


@pytest.mark.parametrize(
    ("columns", "expected_rows", "expected_cell_for_64"),
    ((16, 63, (3, 15)), (25, 40, (2, 13)), (50, 20, (1, 13))),
)
def test_reflow_preserves_inclusive_range_and_selection(
    columns, expected_rows, expected_cell_for_64
):
    viewport = IntegerViewport.for_range(1, 1000, columns)

    assert viewport.end == 1000
    assert viewport.count == 1000
    assert viewport.rows == expected_rows
    assert viewport.cell_for(64) == expected_cell_for_64
    assert viewport.with_columns(25).start == 1
    assert viewport.with_columns(25).end == 1000
    assert viewport.with_columns(25).contains(64)


def test_partial_final_row_has_padding_without_extra_integer_values():
    viewport = IntegerViewport.for_range(1, 1000, 16)
    values = {
        n: {"value": n}
        for n in range(1, 1001)
    }

    assert row_count_for_range(1, 1000, 16) == 63
    assert viewport.integer_at(62, 7) == 1000
    assert viewport.integer_at(62, 8) is None
    grid = build_band_grid(viewport, values, "value")
    flattened = [value for row in grid for value in row if value is not None]
    assert flattened == list(range(1, 1001))
    assert grid[-1][8:] == (None,) * 8


def test_renderer_does_not_make_final_row_padding_selectable():
    registry = create_registry()
    descriptor = registry.get("prime.s2")
    api = MathContext(5)
    rows = {}
    for n in range(1, 6):
        factors = api.factorisation(n)
        rows[n] = {
            "factorisation": factors,
            "S2": sum(exponent * exponent for _, exponent in factors),
        }

    figure = build_landscape_figure(
        IntegerViewport.for_range(1, 5, 3),
        rows,
        (("s2", descriptor),),
        None,
        {},
    )
    heatmap = next(trace for trace in figure.data if trace.type == "heatmap")
    interaction = next(trace for trace in figure.data if trace.type == "scattergl")

    assert heatmap.z[-1][-1] is None
    assert list(interaction.customdata) == [
        ["1", "1 (empty product)", "0"],
        ["2", "2", "1"],
        ["3", "3", "1"],
        ["4", "2^2", "4"],
        ["5", "5", "1"],
    ]


def test_navigation_keeps_the_same_inclusive_range_length():
    viewport = IntegerViewport.for_range(1, 1000, 16)
    following = viewport.page_forward(2000)

    assert (following.start, following.end) == (1001, 2000)
    assert following.page_backward() == viewport
    assert following.page_forward(2000) == following
    assert viewport.jump(2001).end == 3000


def test_viewport_rejects_invalid_dimensions_and_cells():
    with pytest.raises(ValueError):
        IntegerViewport(0, 2, 2)
    with pytest.raises(ValueError):
        IntegerViewport(1, 0, 2)
    with pytest.raises(ValueError):
        IntegerViewport(1, 2, 0)
    with pytest.raises(ValueError):
        IntegerViewport(1, 2, 2).integer_at(2, 0)
    with pytest.raises(ValueError):
        IntegerViewport(1, 2, 2).cell_for(5)


def test_navigation_is_adjacent_and_clamped_without_overlap():
    viewport = IntegerViewport(1, 10, 1)
    following = viewport.page_forward(25)
    assert following.start == 11
    assert following.end == 20
    assert following.page_backward() == viewport
    assert IntegerViewport(11, 10, 1).page_backward().start == 1
    assert IntegerViewport(21, 10, 1).page_forward(25).start == 21
    assert IntegerViewport(1, 10, 1).jump(101).start == 101


def test_viewport_range_clips_at_dataset_boundary():
    viewport = IntegerViewport(991, 10, 1)
    assert viewport.clipped_end(1000) == 1000
    assert viewport.page_forward(1000).start == 991


def test_descriptor_band_grids_share_exact_cell_mapping():
    viewport = IntegerViewport(9, 3, 2)
    data = {
        9: {"s2": 4, "omega": 2},
        10: {"s2": 2, "omega": 2},
        11: {"s2": 1, "omega": 1},
        12: {"s2": 5, "omega": 3},
    }

    assert build_band_grid(viewport, data, "s2") == (
        (4, 2, 1),
        (5, None, None),
    )
    assert build_band_grid(viewport, data, "omega") == (
        (2, 2, 1),
        (3, None, None),
    )


def test_numeric_scaling_auto_fixed_and_constant_values():
    normalised, minimum, maximum = normalise_numeric_values([2, 6, None, 10])
    assert normalised == (0.0, 0.5, None, 1.0)
    assert (minimum, maximum) == (2, 10)

    normalised, minimum, maximum = normalise_numeric_values(
        [2, 6, 10], NumericScale("fixed", 4, 8)
    )
    assert normalised == (0.0, 0.5, 1.0)
    assert (minimum, maximum) == (4, 8)

    normalised, minimum, maximum = normalise_numeric_values([5, 5, None])
    assert normalised == (0.5, 0.5, None)
    assert (minimum, maximum) == (5, 5)


def test_numeric_scaling_keeps_large_integer_values_finite():
    huge = 10**500
    normalised, minimum, maximum = normalise_numeric_values([huge, huge + 1])
    assert normalised == (0.0, 1.0)
    assert minimum == huge
    assert maximum == huge + 1


def test_scale_validation():
    with pytest.raises(ValueError):
        NumericScale("fixed", 1, 1)
    with pytest.raises(ValueError):
        NumericScale("unknown")


def test_dataset_covers_demo_range_and_has_three_default_bands():
    registry = create_registry(PROJECT_ROOT / "extensions")
    reader = DatasetReader(DEMO_DATASET, registry)
    assert (reader.range_start, reader.range_end) == (1, 1000)
    assert all(reader.descriptor_status(descriptor_id) == "available" for descriptor_id in DEFAULT_BANDS)
    rows = reader.read_viewport(1, 1000, DEFAULT_BANDS)
    assert len(rows) == 1000
    assert rows[1]["S2"] == 0
    assert rows[64]["S2"] == 36
    assert rows[64]["Omega"] == 6
    assert rows[64]["omega"] == 1
    assert rows[1000]["factorisation"] == ((2, 3), (5, 3))


def test_dataset_loader_streams_ranges_and_identifies_missing_descriptors():
    registry = create_registry(PROJECT_ROOT / "extensions")
    reader = DatasetReader(DEMO_DATASET, registry)
    rows = reader.read_viewport(997, 1000, ("prime.s2",))
    assert tuple(rows) == (997, 998, 999, 1000)
    with pytest.raises(MissingDescriptorData, match="missing"):
        reader.read_viewport(1, 2, ("prime.euler-totient",))
    with pytest.raises(DatasetError, match="outside dataset coverage"):
        reader.read_viewport(1000, 1001, ("prime.s2",))


def test_inspector_uses_dataset_values_and_handles_one():
    registry = create_registry(PROJECT_ROOT / "extensions")
    reader = DatasetReader(DEMO_DATASET, registry)
    descriptors = tuple(
        (descriptor_id, registry.get(descriptor_id))
        for descriptor_id in DEFAULT_BANDS
    )
    row = reader.read_viewport(1, 1, DEFAULT_BANDS)[1]
    inspection = build_inspector_data(
        1,
        descriptors,
        row,
        {descriptor_id: "available" for descriptor_id in DEFAULT_BANDS},
        MathContext(),
    )
    assert inspection["n"] == 1
    assert inspection["factorisation"] == ()
    assert inspection["valuation_vector"] == ()
    assert inspection["squared_shell_rank"] == 0
    assert inspection["predecessor"] is None
    assert inspection["successor"] == 2
    assert [value["value"] for value in inspection["descriptors"]] == [0, 0, 0]
    assert {value["source"] for value in inspection["descriptors"]} == {"dataset"}


def test_inspector_computes_missing_selected_values_without_fabrication():
    registry = create_registry()
    descriptor = registry.get("prime.s2")
    inspection = build_inspector_data(
        64,
        (("s2", descriptor),),
        None,
        {"prime.s2": "missing"},
        MathContext(),
    )
    assert inspection["factorisation"] == ((2, 6),)
    assert inspection["squared_shell_rank"] == 36
    assert inspection["descriptors"][0]["value"] is None
    assert inspection["descriptors"][0]["source"] == "unavailable"


def test_inspector_uses_shared_store_for_descriptor_missing_from_dataset(tmp_path):
    registry = create_registry()
    reader = DatasetReader(DEMO_DATASET, registry)
    descriptor = registry.get("prime.euler-totient")
    with CalculationService(tmp_path / "calculations.sqlite3") as service:
        outcome = service.calculate_descriptor(descriptor, 12)
        row = reader.read_viewport(12, 12, ())[12]
        inspection = build_inspector_data(
            12,
            (("totient", descriptor),),
            row,
            {descriptor.id: "missing"},
            MathContext(),
            {descriptor.id: outcome.record},
        )

    assert inspection["descriptors"][0]["value"] == 4
    assert inspection["descriptors"][0]["source"] == "shared calculation store"


def test_inspector_does_not_calculate_missing_values_during_render():
    calls = []
    descriptor = Descriptor(
        id="test.no-render-compute",
        name="No render compute",
        description="Must only calculate through the shared service.",
        version="1.0.0",
        output_type=OutputType.INTEGER,
        csv_column="no_render_compute",
        calculate=lambda n, api, params: calls.append(n) or n,
    )
    inspection = build_inspector_data(
        7, (("test", descriptor),), None, {descriptor.id: "available"}, MathContext()
    )
    assert inspection["descriptors"][0]["value"] is None
    assert inspection["descriptors"][0]["source"] == "unavailable"
    assert calls == []


def test_plotly_figure_keeps_multiple_bands_aligned():
    registry = create_registry()
    descriptors = tuple(
        (descriptor_id, registry.get(descriptor_id))
        for descriptor_id in DEFAULT_BANDS
    )
    viewport = IntegerViewport(1, 10, 10)
    api = MathContext(100)
    rows = {}
    for n in range(1, 101):
        factors = api.factorisation(n)
        rows[n] = {
            "factorisation": factors,
            "S2": sum(e * e for _, e in factors),
            "Omega": sum(e for _, e in factors),
            "omega": len(factors),
        }
    figure = build_landscape_figure(viewport, rows, descriptors, 64, {})

    bands = [trace for trace in figure.data if trace.type == "heatmap"]
    interaction_layers = [
        trace for trace in figure.data if trace.type == "scattergl"
    ]
    assert len(bands) == len(interaction_layers) == 3
    assert all(len(trace.z) == 10 and len(trace.z[0]) == 10 for trace in bands)
    assert all(
        len(trace.x) == len(trace.y) == len(trace.customdata) == 100
        for trace in interaction_layers
    )
    assert interaction_layers[0].customdata[63][0] == "64"
    assert interaction_layers[0].marker.color == "rgba(255,255,255,0.01)"
    assert interaction_layers[0].marker.size <= 8
    outlines = [trace for trace in figure.data if trace.type == "scatter"]
    assert len(outlines) == 3
    assert all(list(trace.x) == [3] and list(trace.y) == [6] for trace in outlines)


def test_comparison_figures_keep_range_bands_and_selection_aligned():
    registry = create_registry()
    descriptors = tuple(
        (descriptor_id, registry.get(descriptor_id))
        for descriptor_id in DEFAULT_BANDS
    )
    api = MathContext(1000)
    rows = {}
    for n in range(1, 1001):
        factors = api.factorisation(n)
        rows[n] = {
            "factorisation": factors,
            "S2": sum(exponent * exponent for _, exponent in factors),
            "Omega": sum(exponent for _, exponent in factors),
            "omega": len(factors),
        }

    arrangements = tuple(
        IntegerViewport.for_range(1, 1000, columns)
        for columns in (16, 25, 50)
    )
    assert {(view.start, view.end) for view in arrangements} == {(1, 1000)}

    for viewport in arrangements:
        figure = build_landscape_figure(
            viewport, rows, descriptors, 64, {}
        )
        heatmaps = [trace for trace in figure.data if trace.type == "heatmap"]
        outlines = [trace for trace in figure.data if trace.type == "scatter"]

        assert len(heatmaps) == 3
        assert len(outlines) == 3
        assert all(len(trace.z) == viewport.rows for trace in heatmaps)
        assert all(
            (list(trace.x), list(trace.y))
            == ([viewport.cell_for(64)[1]], [viewport.cell_for(64)[0]])
            for trace in outlines
        )


def test_boolean_and_categorical_bands_use_discrete_legends():
    registry = create_registry(PROJECT_ROOT / "extensions")
    bands = (
        ("boolean", registry.get("prime.indicator")),
        ("categorical", registry.get("example.factorisation-shape")),
    )
    api = MathContext(6)
    rows = {}
    for n in range(1, 7):
        factors = api.factorisation(n)
        rows[n] = {
            "factorisation": factors,
            "is_prime": api.is_prime(n),
            "factorisation_shape": (
                "unit"
                if not factors
                else "prime"
                if len(factors) == 1 and factors[0][1] == 1
                else "prime_power"
                if len(factors) == 1
                else "composite"
            ),
        }

    figure = build_landscape_figure(
        IntegerViewport(1, 3, 2), rows, bands, None, {}
    )
    interaction_layers = [
        trace for trace in figure.data if trace.type == "scattergl"
    ]
    bands = [trace for trace in figure.data if trace.type == "heatmap"]
    assert len(interaction_layers) == len(bands) == 2
    assert list(interaction_layers[0].customdata[0][2:]) == ["False", "unit"]
    assert bands[0].colorbar.ticktext == ("False", "True")
    assert "composite" in bands[1].colorbar.ticktext


def test_dataset_generation_script_makes_1000_integer_demo(tmp_path):
    output = tmp_path / "demo.csv"
    subprocess.run(
        [
            sys.executable,
            str(PROJECT_ROOT / "scripts" / "generate_dataset.py"),
            "--start",
            "1",
            "--end",
            "1000",
            "--output",
            str(output),
            "--store",
            str(tmp_path / "calculations.sqlite3"),
        ],
        cwd=PROJECT_ROOT,
        check=True,
    )
    with output.open(newline="", encoding="utf-8") as data_file:
        rows = list(csv.DictReader(data_file))
    assert len(rows) == 1000
    assert rows[0]["n"] == "1"
    assert rows[-1]["n"] == "1000"
