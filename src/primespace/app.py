"""Local PrimeSpaceExplorer application and Integer Landscape."""

from pathlib import Path
import re
from typing import Any

import streamlit as st

from primespace.calculations import (
    CalculationRecord,
    CalculationService,
    DescriptorRequest,
    default_store_path,
)
from primespace.descriptors import Descriptor, create_registry
from primespace.landscape.dataset import DatasetError, DatasetReader, MissingDescriptorData
from primespace.landscape.inspector import build_inspector_data
from primespace.landscape.model import (
    IntegerViewport,
    NumericScale,
    row_count_for_range,
)
from primespace.landscape.render import build_landscape_figure
from primespace.math import MathContext

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIRECTORY = PROJECT_ROOT / "data"
DEFAULT_BANDS = (
    "prime.s2",
    "prime.big-omega",
    "prime.omega",
)
_GRID_WHEEL = st.components.v2.component(
    "primespace_grid_geometry_wheel",
    js="""
export default function(component) {
    const { setTriggerValue } = component;
    const state = window.__primeSpaceGridWheelState ||
        (window.__primeSpaceGridWheelState = { lastAt: 0, sequence: 0 });

    function onWheel(event) {
        const target = event.target instanceof Element
            ? event.target
            : event.target.parentElement;
        const plot = target && target.closest(".js-plotly-plot");
        if (!plot) return;

        event.preventDefault();
        event.stopImmediatePropagation();
        if (event.deltaY === 0) return;

        const now = performance.now();
        if (now - state.lastAt < 150) return;
        state.lastAt = now;
        state.sequence += 1;
        const activeTab = document.querySelector('[role="tab"][aria-selected="true"]');
        const match = activeTab && activeTab.textContent.match(/(\\d+)\\s+columns/);
        setTriggerValue("columns", {
            direction: event.deltaY < 0 ? 1 : -1,
            sequence: `${Date.now()}-${state.sequence}`,
            arrangement: match ? Number(match[1]) : -1
        });
    }

    document.addEventListener("wheel", onWheel, { capture: true, passive: false });
    return () => document.removeEventListener("wheel", onWheel, true);
}
""",
)


@st.cache_resource
def _shared_calculation_service(path: str) -> CalculationService:
    return CalculationService(Path(path))


def _overlay_cached_viewport_values(
    service: CalculationService,
    reader: DatasetReader,
    bands: tuple[tuple[str, Descriptor], ...],
    rows: dict[int, dict[str, Any]],
    start: int,
    end: int,
    batch_size: int = 1000,
) -> dict[int, dict[str, CalculationRecord]]:
    """Overlay already-persisted values for descriptors absent from the CSV."""
    records_by_integer: dict[int, dict[str, CalculationRecord]] = {}
    missing = tuple(
        descriptor
        for _, descriptor in bands
        if reader.descriptor_status(descriptor.id) != "available"
    )
    for batch_start in range(start, end + 1, batch_size):
        integers = range(batch_start, min(end + 1, batch_start + batch_size))
        for descriptor in missing:
            for n, record in service.cached_descriptor_values(
                descriptor, integers
            ).items():
                if record is None:
                    continue
                rows.setdefault(n, {})[descriptor.csv_column] = record.value
                records_by_integer.setdefault(n, {})[descriptor.id] = record
    return records_by_integer


def _band_key(descriptor_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "-", descriptor_id)


def _update_band(band_key: str) -> None:
    new_id = st.session_state[f"band-select-{band_key}"]
    for band in st.session_state["landscape_bands"]:
        if band["key"] == band_key:
            band["descriptor_id"] = new_id
            return


def _initialise_state(registry) -> None:
    if "landscape_bands" not in st.session_state:
        st.session_state["landscape_bands"] = [
            {"key": _band_key(descriptor_id), "descriptor_id": descriptor_id}
            for descriptor_id in DEFAULT_BANDS
        ]
    st.session_state.setdefault("viewport_start", 1)
    st.session_state.setdefault("viewport_columns", 40)
    st.session_state.setdefault("viewport_end", 1000)
    st.session_state.setdefault("selected_integer", 1)
    st.session_state.setdefault("compare_geometries", False)
    st.session_state.setdefault("compare_columns_a", 16)
    st.session_state.setdefault("compare_columns_b", 25)
    st.session_state.setdefault("compare_columns_c", 50)
    st.session_state.setdefault("last_grid_wheel_sequence", None)


def _format_descriptor(descriptor_id: str, registry) -> str:
    return f"{registry.get(descriptor_id).name} ({descriptor_id})"


def _get_chart_selection(event: Any) -> int | None:
    if event is None:
        return None
    try:
        points = event.selection.points
    except (AttributeError, KeyError):
        return None
    for point in reversed(points):
        customdata = point.get("customdata")
        if isinstance(customdata, (list, tuple)) and customdata:
            try:
                return int(customdata[0])
            except (TypeError, ValueError):
                continue
        if isinstance(customdata, int):
            return customdata
    return None


def _update_selected_integer(chart_key: str, minimum: int, maximum: int) -> None:
    selected_n = _get_chart_selection(st.session_state.get(chart_key))
    if selected_n is not None and minimum <= selected_n <= maximum:
        st.session_state["selected_integer"] = selected_n


def _write_viewport(viewport: IntegerViewport) -> None:
    st.session_state["viewport_start"] = viewport.start
    st.session_state["viewport_end"] = viewport.end


def _current_viewport() -> IntegerViewport:
    return IntegerViewport.for_range(
        int(st.session_state["viewport_start"]),
        int(st.session_state["viewport_end"]),
        int(st.session_state["viewport_columns"]),
    )


def _jump_to_integer() -> None:
    _write_viewport(_current_viewport().jump(int(st.session_state["jump-target"])))


def _page_viewport_backward() -> None:
    _write_viewport(_current_viewport().page_backward())


def _page_viewport_forward(coverage_end: int) -> None:
    _write_viewport(_current_viewport().page_forward(coverage_end))


def _change_viewport_columns(delta: int) -> None:
    st.session_state["viewport_columns"] = max(
        1, int(st.session_state["viewport_columns"]) + delta
    )


def _apply_column_wheel(event: Any) -> None:
    if not isinstance(event, dict):
        return
    sequence = event.get("sequence")
    direction = event.get("direction")
    last_sequence = st.session_state["last_grid_wheel_sequence"]
    if (
        isinstance(sequence, str)
        and sequence
        and sequence != last_sequence
        and direction in {-1, 1}
    ):
        st.session_state["last_grid_wheel_sequence"] = sequence
        arrangement_columns = event.get("arrangement")
        comparison_keys = (
            "compare_columns_a",
            "compare_columns_b",
            "compare_columns_c",
        )
        matching_key = next(
            (
                key
                for key in comparison_keys
                if st.session_state[key] == arrangement_columns
            ),
            None,
        )
        if st.session_state["compare_geometries"] and matching_key is not None:
            key = matching_key
        else:
            key = "viewport_columns"
        st.session_state[key] = max(1, st.session_state[key] + direction)


def _render_landscape_chart(
    viewport: IntegerViewport,
    rows: dict[int, dict[str, Any]],
    bands: tuple[tuple[str, Descriptor], ...],
    selected_n: int,
    scales: dict[str, NumericScale],
    chart_key: str,
    reader: DatasetReader,
) -> None:
    st.plotly_chart(
        build_landscape_figure(viewport, rows, bands, selected_n, scales),
        key=chart_key,
        on_select=lambda: _update_selected_integer(
            chart_key, reader.range_start, reader.range_end
        ),
        selection_mode="points",
        width="stretch",
        config={
            "displaylogo": False,
            "scrollZoom": False,
            "responsive": True,
        },
    )


def _render_band_controls(registry, reader) -> tuple[tuple[str, Descriptor], ...]:
    bands = st.session_state["landscape_bands"]
    with st.container(border=True):
        st.subheader("Descriptor bands")
        for index, band in enumerate(list(bands)):
            descriptor = registry.get(band["descriptor_id"])
            status = reader.descriptor_status(descriptor.id)
            with st.container():
                controls = st.columns([5, 1, 1, 1])
                with controls[0]:
                    choices = [
                        candidate.id
                        for candidate in registry.descriptors()
                        if candidate.id == descriptor.id
                        or candidate.id
                        not in {
                            other["descriptor_id"]
                            for other in bands
                            if other["key"] != band["key"]
                        }
                    ]
                    st.selectbox(
                        f"Band {index + 1}",
                        choices,
                        index=choices.index(descriptor.id),
                        format_func=lambda value: _format_descriptor(value, registry),
                        key=f"band-select-{band['key']}",
                        on_change=_update_band,
                        args=(band["key"],),
                        label_visibility="collapsed",
                    )
                with controls[1]:
                    if st.button(
                        "↑",
                        key=f"band-up-{band['key']}",
                        disabled=index == 0,
                        help="Move band up",
                    ):
                        bands[index - 1], bands[index] = bands[index], bands[index - 1]
                        st.rerun()
                with controls[2]:
                    if st.button(
                        "↓",
                        key=f"band-down-{band['key']}",
                        disabled=index == len(bands) - 1,
                        help="Move band down",
                    ):
                        bands[index + 1], bands[index] = bands[index], bands[index + 1]
                        st.rerun()
                with controls[3]:
                    if st.button(
                        "×",
                        key=f"band-remove-{band['key']}",
                        disabled=len(bands) == 1,
                        help="Remove band",
                    ):
                        bands.pop(index)
                        st.rerun()
                if status != "available":
                    reason = (
                        "is not included in this dataset"
                        if status == "missing"
                        else "was generated with a different calculation identity"
                    )
                    st.caption(
                        f"{descriptor.name} {reason}; stored values are checked below."
                    )
                if descriptor.output_type.value in {"integer", "real"}:
                    _render_scale_controls(band, descriptor)

        used_ids = {band["descriptor_id"] for band in bands}
        remaining = [
            descriptor.id
            for descriptor in registry.descriptors()
            if descriptor.id not in used_ids
        ]
        if remaining:
            add_columns = st.columns([5, 1])
            with add_columns[0]:
                new_descriptor_id = st.selectbox(
                    "Available descriptors",
                    remaining,
                    format_func=lambda value: _format_descriptor(value, registry),
                    key="descriptor-to-add",
                )
            with add_columns[1]:
                if st.button("Add band", key="add-descriptor-band"):
                    bands.append(
                        {
                            "key": f"added-{len(bands)}-{_band_key(new_descriptor_id)}",
                            "descriptor_id": new_descriptor_id,
                        }
                    )
                    st.rerun()
    return tuple(
        (band["key"], registry.get(band["descriptor_id"])) for band in bands
    )


def _render_scale_controls(band, descriptor) -> NumericScale:
    scale_key = f"scale-mode-{band['key']}"
    st.session_state.setdefault(scale_key, "auto")
    mode = st.selectbox(
        f"{descriptor.name} scale",
        ("auto", "fixed"),
        key=scale_key,
        format_func=lambda value: "Automatic linear" if value == "auto" else "Fixed linear",
    )
    if mode == "auto":
        return NumericScale()

    minimum_key = f"scale-min-{band['key']}"
    maximum_key = f"scale-max-{band['key']}"
    st.session_state.setdefault(minimum_key, 0.0)
    st.session_state.setdefault(maximum_key, 10.0)
    bounds = st.columns(2)
    minimum = bounds[0].number_input(
        f"{descriptor.name} minimum",
        key=minimum_key,
        label_visibility="collapsed",
        help="Fixed colour-scale minimum",
    )
    maximum = bounds[1].number_input(
        f"{descriptor.name} maximum",
        key=maximum_key,
        label_visibility="collapsed",
        help="Fixed colour-scale maximum",
    )
    if minimum >= maximum:
        st.error("Scale minimum must be less than the maximum.")
        return NumericScale()
    return NumericScale("fixed", minimum, maximum)


def _render_inspector(
    selected_n: int,
    bands: tuple[tuple[str, Descriptor], ...],
    dataset_row: dict[str, Any] | None,
    availability: dict[str, str],
    calculation_records: dict[str, CalculationRecord | None] | None = None,
) -> None:
    st.subheader("Integer inspector")
    inspection = build_inspector_data(
        selected_n,
        bands,
        dataset_row,
        availability,
        MathContext(),
        calculation_records,
    )
    factors = inspection["factorisation"]
    factorisation_text = (
        " × ".join(
            str(prime) if exponent == 1 else f"{prime}^{exponent}"
            for prime, exponent in factors
        )
        or "1 (empty product)"
    )
    vector_text = ", ".join(f"({prime}, {exponent})" for prime, exponent in factors) or "empty"
    summary = st.columns(3)
    summary[0].metric("Integer", f"{selected_n:,}")
    summary[1].metric("Factorisation", factorisation_text)
    summary[2].metric("S₂ shell rank", inspection["squared_shell_rank"])
    st.caption(f"Sparse valuation vector: {vector_text}")

    values = []
    for descriptor_value in inspection["descriptors"]:
        value = descriptor_value["value"]
        source = descriptor_value["source"]
        if source == "unavailable":
            shown = "not calculated in this dataset"
        elif value is None:
            shown = "undefined"
        else:
            shown = str(value)
        values.append(
            {
                "Descriptor": descriptor_value["name"],
                "Value": shown,
                "Source": source,
            }
        )
    st.dataframe(values, hide_index=True, width="stretch")
    neighbours = st.columns(2)
    predecessor = inspection["predecessor"]
    neighbours[0].metric(
        "Predecessor", "None" if predecessor is None else f"{predecessor:,}"
    )
    neighbours[1].metric("Successor", f"{inspection['successor']:,}")


def main() -> None:
    st.set_page_config(
        page_title="PrimeSpaceExplorer — Integer Landscape",
        page_icon="∑",
        layout="wide",
    )
    registry = create_registry(PROJECT_ROOT / "extensions")
    _initialise_state(registry)
    calculation_service = _shared_calculation_service(str(default_store_path()))
    wheel_result = _GRID_WHEEL(on_columns_change=lambda: None)
    _apply_column_wheel(wheel_result.columns)

    st.title("PrimeSpaceExplorer")
    st.caption("Integer Landscape · consecutive integers in prime-coordinate space")

    dataset_paths = sorted(
        path
        for path in DATA_DIRECTORY.glob("*.csv")
        if path.with_suffix(".metadata.json").is_file()
    )
    if not dataset_paths:
        st.error("No CSV dataset with metadata was found in the local data folder.")
        st.code(
            "python scripts/generate_dataset.py --start 1 --end 1000",
            language="powershell",
        )
        st.stop()
    preferred = DATA_DIRECTORY / "integers_1_1000.csv"
    default_path = preferred if preferred in dataset_paths else dataset_paths[0]
    with st.sidebar:
        st.header("Landscape controls")
        dataset_path = st.selectbox(
            "Dataset",
            dataset_paths,
            index=dataset_paths.index(default_path),
            format_func=lambda path: path.name,
            key="selected-dataset",
        )
        st.caption("Choose a local CSV dataset. Coverage is defined by its metadata.")
        with st.expander("Calculation store"):
            stats = calculation_service.stats()
            st.metric("Permanent records", f"{stats.permanent_records:,}")
            st.caption(
                f"Cache hits {stats.cache_hits:,} · misses {stats.cache_misses:,} · "
                f"new calculations {stats.new_calculations:,} · "
                f"failures {stats.failed_calculations:,} · "
                f"incomplete {stats.incomplete_calculations:,}"
            )
            st.caption(
                f"Storage {stats.storage_bytes:,} bytes · "
                f"memory cache {stats.memory_cache_entries:,}/"
                f"{stats.memory_cache_capacity:,}"
            )
            st.caption(f"Cache rebuild status: {stats.cache_rebuild_status}")
            st.caption(f"Store file: {calculation_service.store.path}")
            cache_actions = st.columns(2)
            if cache_actions[0].button("Clear cache", key="clear-calculation-cache"):
                calculation_service.clear_cache()
                st.rerun()
            if cache_actions[1].button("Rebuild cache", key="rebuild-calculation-cache"):
                rebuilt = calculation_service.rebuild_cache()
                st.success(f"Rebuilt cache with {rebuilt:,} recent records.")

    try:
        reader = DatasetReader(dataset_path, registry)
    except (DatasetError, OSError) as error:
        st.error(f"Could not load dataset: {error}")
        st.stop()

    with st.sidebar:
        st.subheader("Viewport")
        selected_integer = st.session_state.get("selected_integer", reader.range_start)
        if not reader.range_start <= selected_integer <= reader.range_end:
            selected_integer = reader.range_start
            st.session_state["selected_integer"] = selected_integer
        st.number_input(
            "Selected integer",
            min_value=reader.range_start,
            max_value=reader.range_end,
            step=1,
            key="selected_integer",
        )
        if st.session_state["viewport_end"] < st.session_state["viewport_start"]:
            st.session_state["viewport_end"] = st.session_state["viewport_start"]
        range_columns = st.columns(2)
        start = range_columns[0].number_input(
            "Starting integer",
            min_value=1,
            step=1,
            key="viewport_start",
        )
        end = range_columns[1].number_input(
            "Ending integer",
            min_value=int(start),
            step=1,
            key="viewport_end",
        )
        geometry_controls = st.columns([4, 1, 1])
        columns = geometry_controls[0].number_input(
            "Columns",
            min_value=1,
            step=1,
            key="viewport_columns",
            help="The inclusive integer range stays fixed when columns change.",
        )
        geometry_controls[1].button(
            "−",
            key="fewer-columns",
            help="Decrease columns",
            on_click=_change_viewport_columns,
            args=(-1,),
        )
        geometry_controls[2].button(
            "+",
            key="more-columns",
            help="Increase columns",
            on_click=_change_viewport_columns,
            args=(1,),
        )
        st.caption("Mouse wheel over a landscape grid: up adds a column; down removes one.")
        viewport = IntegerViewport.for_range(int(start), int(end), int(columns))
        st.number_input(
            "Jump to integer",
            min_value=1,
            step=1,
            value=int(start),
            key="jump-target",
        )
        st.button(
            "Jump",
            width="stretch",
            on_click=_jump_to_integer,
        )
        page_columns = st.columns(2)
        with page_columns[0]:
            st.button(
                "← Previous",
                width="stretch",
                disabled=viewport.start <= reader.range_start,
                on_click=_page_viewport_backward,
            )
        with page_columns[1]:
            st.button(
                "Next →",
                width="stretch",
                disabled=viewport.end >= reader.range_end,
                on_click=_page_viewport_forward,
                args=(reader.range_end,),
            )
        st.caption(
            f"Dataset coverage: {reader.range_start:,}–{reader.range_end:,}"
        )
        compare = st.checkbox(
            "Compare grid geometries",
            key="compare_geometries",
            help="Show the same integer range with multiple column counts.",
        )
        comparison_columns = ()
        if compare:
            comparison_controls = st.columns(3)
            comparison_columns = tuple(
                int(control.number_input(
                    f"Arrangement {label} columns",
                    min_value=1,
                    step=1,
                    key=key,
                ))
                for control, label, key in zip(
                    comparison_controls,
                    ("A", "B", "C"),
                    ("compare_columns_a", "compare_columns_b", "compare_columns_c"),
                )
            )

    available_start = max(viewport.start, reader.range_start)
    available_end = min(viewport.end, reader.range_end)
    if available_start > available_end:
        st.warning(
            f"Range {viewport.start:,}–{viewport.end:,} is outside this dataset's coverage "
            f"({reader.range_start:,}–{reader.range_end:,}). Generate or select a "
            "dataset that covers this range."
        )
        available_rows: dict[int, dict[str, Any]] = {}
    else:
        available_rows = {}

    bands = _render_band_controls(registry, reader)
    usable_bands = bands
    available_descriptor_ids = tuple(
        descriptor.id
        for _, descriptor in bands
        if reader.descriptor_status(descriptor.id) == "available"
    )
    if available_start <= available_end:
        try:
            available_rows = reader.read_viewport(
                available_start,
                available_end,
                available_descriptor_ids,
            )
        except (DatasetError, MissingDescriptorData) as error:
            st.error(f"Could not read the selected viewport: {error}")
            st.stop()
    stored_records = _overlay_cached_viewport_values(
        calculation_service,
        reader,
        bands,
        available_rows,
        available_start,
        available_end,
    ) if available_start <= available_end else {}
    missing_bands = tuple(
        (key, descriptor)
        for key, descriptor in bands
        if reader.descriptor_status(descriptor.id) != "available"
    )
    missing_calculations = sum(
        1
        for n in range(available_start, available_end + 1)
        for _, descriptor in missing_bands
        if n not in stored_records
        or descriptor.id not in stored_records[n]
    ) if available_start <= available_end else 0
    if missing_bands:
        if missing_calculations:
            st.info(
                f"{missing_calculations:,} descriptor values are not in the dataset "
                "or shared store. Calculate and persist them for this covered range:"
            )
            if st.button(
                "Calculate missing values for this viewport",
                key="calculate-missing-viewport-values",
                disabled=available_start > available_end,
            ):
                total = missing_calculations
                completed = 0
                progress = st.progress(0.0, text="Preparing calculations")
                pending_requests: list[DescriptorRequest] = []
                pending_locations: list[tuple[int, Descriptor]] = []

                def persist_batch() -> None:
                    nonlocal completed
                    outcomes = calculation_service.calculate_descriptors(
                        tuple(pending_requests)
                    )
                    for location, outcome in zip(pending_locations, outcomes):
                        n, descriptor = location
                        available_rows.setdefault(n, {})[
                            descriptor.csv_column
                        ] = outcome.value
                        stored_records.setdefault(n, {})[descriptor.id] = outcome.record
                    completed += len(pending_requests)
                    calculation_service.math_api.clear_cache()
                    pending_requests.clear()
                    pending_locations.clear()
                    progress.progress(
                        min(1.0, completed / total),
                        text=f"Calculated {completed:,} of {total:,} missing values",
                    )

                for n in range(available_start, available_end + 1):
                    for _, descriptor in missing_bands:
                        if (
                            n in stored_records
                            and descriptor.id in stored_records[n]
                        ):
                            continue
                        pending_requests.append(
                            DescriptorRequest(
                                descriptor,
                                n,
                                provenance={
                                    "source": "integer-landscape",
                                    "dataset": dataset_path.name,
                                    "viewport_start": viewport.start,
                                    "viewport_end": viewport.end,
                                },
                            )
                        )
                        pending_locations.append((n, descriptor))
                        if len(pending_requests) >= 1000:
                            persist_batch()
                if pending_requests:
                    persist_batch()
                progress.empty()
                st.success(
                    f"Persisted {completed:,} descriptor values in the shared store."
                )

    st.subheader(f"Integers {viewport.start:,}–{viewport.end:,}")
    if compare:
        st.caption(
            f"{viewport.count:,} integers · shared range · {dataset_path.name}"
        )
    else:
        st.caption(
            f"{viewport.count:,} integers · {viewport.columns} columns × "
            f"{viewport.rows} rows · {dataset_path.name}"
        )
    if viewport.start < reader.range_start or viewport.end > reader.range_end:
        st.caption(
            f"Dataset values are available only for "
            f"{reader.range_start:,}–{reader.range_end:,}; cells outside coverage "
            "remain empty."
        )

    if not usable_bands:
        st.info("Add a descriptor band to explore its values.")
    else:
        scale_settings = {}
        for key, descriptor in usable_bands:
            if descriptor.output_type.value in {"integer", "real"}:
                mode = st.session_state.get(f"scale-mode-{key}", "auto")
                if mode == "fixed":
                    minimum = st.session_state.get(f"scale-min-{key}", 0.0)
                    maximum = st.session_state.get(f"scale-max-{key}", 10.0)
                    if minimum < maximum:
                        scale_settings[key] = NumericScale("fixed", minimum, maximum)
                    else:
                        scale_settings[key] = NumericScale()
                else:
                    scale_settings[key] = NumericScale()

        selected_n = int(st.session_state.get("selected_integer", viewport.start))
        if compare:
            arrangements = tuple(
                viewport.with_columns(arrangement_columns)
                for arrangement_columns in comparison_columns
            )
            tabs = st.tabs(
                [
                    f"{arrangement.columns} columns × {arrangement.rows} rows"
                    for arrangement in arrangements
                ]
            )
            for arrangement, tab in zip(arrangements, tabs):
                with tab:
                    if arrangement.contains(selected_n):
                        row, column = arrangement.cell_for(selected_n)
                        st.caption(
                            f"Selected {selected_n:,}: row {row + 1}, "
                            f"column {column + 1}."
                        )
                    else:
                        st.caption("Selected integer is outside this range.")
                    chart_key = (
                        f"landscape-chart-{dataset_path.name}-"
                        f"{arrangement.start}-{arrangement.end}-"
                        f"{arrangement.columns}"
                    )
                    _render_landscape_chart(
                        arrangement,
                        available_rows,
                        usable_bands,
                        selected_n,
                        scale_settings,
                        chart_key,
                        reader,
                    )
        else:
            chart_key = (
                f"landscape-chart-{dataset_path.name}-"
                f"{viewport.start}-{viewport.end}-{viewport.columns}"
            )
            _render_landscape_chart(
                viewport,
                available_rows,
                usable_bands,
                selected_n,
                scale_settings,
                chart_key,
                reader,
            )

    if any(
        reader.descriptor_status(descriptor.id) != "available"
        for _, descriptor in bands
    ):
        st.caption(
            "Grey cells indicate undefined values, uncovered integers, or missing "
            "calculations. Values can be calculated into the shared store for the "
            "current dataset-covered viewport."
        )
    else:
        st.caption("Grey cells indicate undefined or uncovered values.")

    selected_n = int(st.session_state.get("selected_integer", viewport.start))
    selected_row = available_rows.get(selected_n)
    if selected_row is None and reader.range_start <= selected_n <= reader.range_end:
        selected_ids = tuple(
            descriptor_id
            for descriptor_id in available_descriptor_ids
        )
        selected_row = reader.read_viewport(selected_n, selected_n, selected_ids).get(
            selected_n
        )
    if not (viewport.start <= selected_n <= viewport.end):
        st.caption("Selected integer is outside the current viewport.")
    availability = {
        descriptor.id: reader.descriptor_status(descriptor.id)
        for _, descriptor in bands
    }
    selected_records = stored_records.get(selected_n, {})
    if not (available_start <= selected_n <= available_end):
        selected_records = {}
        for _, descriptor in missing_bands:
            selected_records[descriptor.id] = calculation_service.cached_descriptor_values(
                descriptor, (selected_n,)
            )[selected_n]
    _render_inspector(
        selected_n,
        bands,
        selected_row,
        availability,
        selected_records,
    )


if __name__ == "__main__":
    main()
