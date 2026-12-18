"""Plotly renderer for aligned Integer Landscape descriptor bands."""

from typing import Any

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from primespace.descriptors import Descriptor
from .model import IntegerViewport, NumericScale, build_band_grid, normalise_numeric_values


_NUMERIC_SCALE = [
    [0.0, "#25364a"],
    [0.5, "#4c91a7"],
    [1.0, "#f2c879"],
]
_BOOLEAN_SCALE = [
    [0.0, "#566477"],
    [0.4999, "#566477"],
    [0.5, "#e5aa4f"],
    [1.0, "#e5aa4f"],
]
_CATEGORY_PALETTE = [
    "#5f9ea0",
    "#e1a95f",
    "#8e79b8",
    "#d17670",
    "#63a77a",
    "#658cc3",
    "#c77da4",
    "#a8875c",
]


def build_landscape_figure(
    viewport: IntegerViewport,
    rows: dict[int, dict[str, Any]],
    bands: tuple[tuple[str, Descriptor], ...],
    selected_n: int | None,
    scales: dict[str, NumericScale],
) -> go.Figure:
    """Build aligned heatmap bands with a WebGL hover/selection layer."""
    figure = make_subplots(
        rows=len(bands),
        cols=1,
        shared_xaxes=True,
        vertical_spacing=min(0.06, 0.02 * max(1, len(bands))),
        subplot_titles=[descriptor.name for _, descriptor in bands],
    )
    customdata = _hover_grid(viewport, rows, bands)
    marker_size = max(
        1,
        min(
            8,
            600 / viewport.columns,
            (110 + viewport.rows * 13) / viewport.rows - 2,
        ),
    )
    for band_index, (band_key, descriptor) in enumerate(bands, start=1):
        matrix = build_band_grid(viewport, rows, descriptor.csv_column)
        present_values = [
            value for band_row in matrix for value in band_row if value is not None
        ]
        colors, colorscale, cmin, cmax, colorbar = _encoding(
            descriptor,
            matrix,
            present_values,
            scales.get(band_key, NumericScale()),
            band_index,
            len(bands),
        )
        figure.add_trace(
            go.Heatmap(
                z=colors,
                x=list(range(viewport.columns)),
                y=list(range(viewport.rows)),
                colorscale=colorscale,
                zmin=cmin,
                zmax=cmax,
                colorbar=colorbar,
                xgap=2,
                ygap=2,
                hoverinfo="skip",
                showscale=True,
                name=descriptor.name,
            ),
            row=band_index,
            col=1,
        )
        visible_cells = [
            (row_index, column_index, customdata[row_index][column_index])
            for row_index in range(viewport.rows)
            for column_index in range(viewport.columns)
            if viewport.integer_at(row_index, column_index) is not None
        ]
        figure.add_trace(
            go.Scattergl(
                x=[column_index for _, column_index, _ in visible_cells],
                y=[row_index for row_index, _, _ in visible_cells],
                customdata=[cell_data for _, _, cell_data in visible_cells],
                mode="markers",
                marker={
                    "symbol": "square",
                    "size": marker_size,
                    "color": "rgba(255,255,255,0.01)",
                    "line": {"width": 0},
                },
                hovertemplate=_hover_template(bands, band_index - 1),
                name=f"{descriptor.name} interaction layer",
                showlegend=False,
            ),
            row=band_index,
            col=1,
        )
        if selected_n is not None and viewport.contains(selected_n):
            row, column = viewport.cell_for(selected_n)
            figure.add_trace(
                go.Scatter(
                    x=[column],
                    y=[row],
                    mode="markers",
                    marker={
                        "symbol": "square-open",
                        "size": marker_size + 5,
                        "color": "#fff2a8",
                        "line": {"color": "#17212b", "width": 2},
                    },
                    hoverinfo="skip",
                    showlegend=False,
                ),
                row=band_index,
                col=1,
            )

        figure.update_yaxes(
            autorange="reversed",
            range=[viewport.rows - 0.5, -0.5],
            tickmode="array",
            tickvals=list(range(viewport.rows)),
            ticktext=[str(row + 1) for row in range(viewport.rows)],
            showticklabels=viewport.rows <= 30,
            title_text="row" if band_index == 1 else None,
            row=band_index,
            col=1,
        )

    figure.update_xaxes(
        range=[-0.5, viewport.columns - 0.5],
        tickmode="array",
        tickvals=list(range(viewport.columns)),
        ticktext=[str(column + 1) for column in range(viewport.columns)],
        showticklabels=True,
        title_text="column",
    )
    height = max(390, min(1800, len(bands) * (110 + viewport.rows * 13)))
    figure.update_layout(
        template="plotly_dark",
        height=height,
        margin={"l": 55, "r": 130, "t": 55, "b": 45},
        paper_bgcolor="#111923",
        plot_bgcolor="#545d68",
        font={"color": "#e6edf3", "size": 11},
        clickmode="event+select",
        dragmode="pan",
        hoverlabel={"bgcolor": "#182330", "font": {"color": "#f2f4f7"}},
        showlegend=False,
    )
    return figure


def _encoding(descriptor, matrix, values, scale, band_index, band_count):
    output_type = descriptor.output_type.value
    colorbar = {
        "x": 1.02,
        "y": 1 - ((band_index - 0.5) / band_count),
        "len": 0.82 / band_count,
        "thickness": 14,
        "title": {"text": descriptor.csv_column, "side": "right"},
        "outlinewidth": 0,
    }
    if output_type == "boolean":
        colorbar.update(
            {
                "tickmode": "array",
                "tickvals": [0, 1],
                "ticktext": ["False", "True"],
            }
        )
        return (
            [[None if value is None else int(value) for value in row] for row in matrix],
            _BOOLEAN_SCALE,
            0,
            1,
            colorbar,
        )
    if output_type == "categorical":
        categories = sorted({str(value) for value in values})
        count = max(1, len(categories))
        category_index = {category: index for index, category in enumerate(categories)}
        colorscale = []
        for index, category in enumerate(categories):
            left = 0.0 if index == 0 else (index - 0.5) / (count - 1)
            right = 1.0 if index == count - 1 else (index + 0.5) / (count - 1)
            color = _CATEGORY_PALETTE[index % len(_CATEGORY_PALETTE)]
            colorscale.extend([[left, color], [right, color]])
        colorbar.update(
            {
                "tickmode": "array",
                "tickvals": list(range(len(categories))),
                "ticktext": categories,
            }
        )
        return (
            [
                [None if value is None else category_index[str(value)] for value in row]
                for row in matrix
            ],
            colorscale or [[0, "#657383"], [1, "#657383"]],
            0,
            max(1, len(categories) - 1),
            colorbar,
        )

    present_numeric = [value for value in values if isinstance(value, (int, float))]
    normalised, minimum, maximum = normalise_numeric_values(present_numeric, scale)
    normalised_by_value = {}
    for value, normalized_value in zip(present_numeric, normalised):
        normalised_by_value.setdefault(value, normalized_value)
    z = [
        [None if value is None else normalised_by_value[value] for value in row]
        for row in matrix
    ]
    colorbar.update(
        {
            "tickmode": "array",
            "tickvals": [0, 1],
            "ticktext": [str(minimum), str(maximum)],
        }
    )
    return z, _NUMERIC_SCALE, 0, 1, colorbar


def _hover_grid(viewport, rows, bands):
    result = []
    for row_index in range(viewport.rows):
        hover_row = []
        for column_index in range(viewport.columns):
            n = viewport.integer_at(row_index, column_index)
            if n is None:
                hover_row.append(
                    [None, "outside selected range", *[None for _ in bands]]
                )
                continue
            row = rows.get(n)
            if row is None:
                hover_row.append([str(n), "not in dataset", *[None for _ in bands]])
                continue
            factorisation = row["factorisation"]
            factor_text = (
                " × ".join(
                    str(prime) if exponent == 1 else f"{prime}^{exponent}"
                    for prime, exponent in factorisation
                )
                or "1 (empty product)"
            )
            hover_row.append(
                [
                    str(n),
                    factor_text,
                    *[
                        _display_value(row.get(descriptor.csv_column))
                        for _, descriptor in bands
                    ],
                ]
            )
        result.append(hover_row)
    return result


def _display_value(value):
    if value is None:
        return "undefined"
    if isinstance(value, bool):
        return str(value)
    return str(value)


def _hover_template(bands, current_band_index):
    lines = ["<b>n=%{customdata[0]}</b>", "factorisation: %{customdata[1]}"]
    lines.extend(
        f"{descriptor.csv_column}: %{{customdata[{index + 2}]}}"
        for index, (_, descriptor) in enumerate(bands)
    )
    return "<br>".join(lines) + f"<extra>{bands[current_band_index][1].name}</extra>"
