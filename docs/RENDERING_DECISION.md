# Integer Landscape rendering decision

## Selected renderer

The MVP uses Plotly heatmaps for the visible cell colours, with a transparent
`Scattergl` interaction layer above each heatmap, embedded in the existing
Streamlit application. A heatmap keeps cells visually contiguous at narrow
browser widths; the WebGL layer supplies exact hover data and the point
selection event required by Streamlit. All bands use the same integer x/y
cell coordinates.

The actual 1,000-integer demonstration dataset is generated locally and
rendered in the browser as three aligned bands. Plotly's WebGL scatter path
keeps each band as compact coordinate and colour arrays rather than creating
a Streamlit widget for every cell. Marker colour is a visual scale only;
exact descriptor values remain strings in hover data and the inspector.

## Compared approaches

| Approach | Fit for this MVP | Trade-offs |
|---|---|---|
| Streamlit dataframe/table | Good for exact tabular inspection and row selection | Does not provide a row-major grid of square cells with independently scaled, aligned descriptor bands. |
| Plotly heatmap | Compact and fast, with per-cell hover, axes, pan/zoom, and independent colourbars | Browser smoke testing showed that heatmap cell clicks did not produce the Streamlit point-selection event required to select an integer. |
| Plotly heatmap + `Scattergl` interaction layer | Selected | Heatmaps provide compact, contiguous cells and per-band scales/colorbars; a transparent WebGL point layer provides hover and click selection. |
| Custom HTML/Canvas component | Potential later alternative | Could provide tighter control over virtualized rendering and interactions, but needs a custom component bridge and a separate frontend testing/maintenance surface. Not justified for the current 1,000-cell viewport. |

Plotly was added as a direct project dependency rather than relying on
Streamlit's optional integrations. Numeric bands use a per-band linear scale
and exact-value colorbar endpoints. Boolean and categorical bands use discrete
color mappings. Undefined/uncovered cells have a distinct muted color.

## Current limits

The application streams only the requested CSV rows into its view model, but
seeking a high starting integer currently scans earlier CSV rows because the
format is sequential. This avoids loading the entire dataset into memory and
keeps CSV as the storage format, but high-offset navigation on very large CSV
files can take longer. If that becomes a measured bottleneck, a lightweight
seek index or chunked CSV format can be evaluated without changing the
mathematical or descriptor APIs.

The 1,000-integer demo uses three heatmaps and three WebGL interaction traces.
This is not claimed as a benchmarked renderer for arbitrarily large viewports.
Viewport size remains user-configurable and is not hard-capped by the
application.

The grid-width wheel listener uses Streamlit's v2 component API and handles
wheel events only over Plotly grids; it prevents those events from triggering
Plotly scroll zoom. In comparison mode, a wheel event updates the geometry of
the arrangement under the pointer. Toolbar zoom remains available. The v2
component runs trusted project code in the app page, uses no remote JavaScript,
and adds no package dependency.
