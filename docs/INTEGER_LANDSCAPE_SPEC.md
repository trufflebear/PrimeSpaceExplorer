# Integer Landscape — Functional Specification, Release 0.1

## 1. Purpose

The Integer Landscape is the first major user-facing feature of PrimeSpaceExplorer.

It presents a consecutive range of positive integers as a spatial grid. Each integer occupies a cell. The cell's visual appearance represents one or more mathematical properties of that integer.

The purpose is exploratory: enable human visual pattern recognition across arithmetic sequences and structures.

The Landscape is not merely a chart of a function. It is a configurable visual workspace in which multiple properties can be aligned over the same integers.

## 2. Core concepts

### 2.1 Integer sequence

The horizontal ordering is the natural order of integers. Cells are laid out left-to-right, then top-to-bottom, with a configurable number of columns or a layout responsive to the viewport.

The mapping from a cell to its integer must be exact, stable and inspectable.

### 2.2 Viewport

The viewport is always finite. It identifies the currently displayed integer interval:

\[
[a,b],\quad 1\leq a\leq b.
\]

The user can navigate to any valid positive-integer range supported by the application and machine.

The viewport is not the same as the mathematical research scope or the available dataset coverage.

Grid geometry is configured independently of that interval. The inclusive
start/end integers remain fixed when the column count changes; row count is
derived as the ceiling of range length divided by columns. A partial final row
contains no extra integer cells.

### 2.3 Cell

Each integer has a cell. At close zoom, the cell may display a number and a detailed visual encoding. At wider zoom, labels and detailed factorisation graphics may be suppressed.

### 2.4 Band

A band is one aligned row or panel of cells displaying a selected descriptor or structural property over the same integer sequence.

Multiple bands share the same integer-to-cell mapping. Scrolling or changing the range must keep them aligned.

### 2.5 Visual encoding

A visual encoding maps a descriptor value or factorisation structure to visual attributes, such as:
- Colour.
- Height or bar length.
- Shape.
- Symbol.
- Repetition or count of marks.
- Compact geometric composition.

Visual encoding is separate from mathematical descriptor calculation.

## 3. First-release user stories

1. As a user, I can open the application and see a default Integer Landscape over a modest finite range.
2. I can enter a start and end integer and display that range.
3. I can choose a descriptor such as squared shell rank and colour cells by its value.
4. I can add a second and third descriptor band, aligned to the same integers.
5. I can select an individual cell and see which integer it represents.
6. I can inspect its prime factorisation and descriptor values.
7. I can scroll or navigate to earlier and later integer ranges.
8. I can change the number of columns or cell dimensions where appropriate.
9. I can zoom between overview, compact-cell and detailed-cell presentations.
10. I can choose how numeric values map to colours and see the legend.
11. I can switch a band to another supported visual encoding without changing the underlying mathematics.
12. I can select a range of cells and obtain the corresponding integer interval or selected integer set.
13. I can save and reload a view configuration.
14. I can export the visible underlying data and, where supported, an image of the view.

## 4. Initial properties

The first release should include at least:

- Squared shell rank:
  \[
  S_2(n)=\sum_p v_p(n)^2.
  \]
- Total prime multiplicity:
  \[
  \Omega(n)=\sum_p v_p(n).
  \]
- Number of distinct prime factors:
  \[
  \omega(n)=\#\{p:v_p(n)>0\}.
  \]
- Maximum prime exponent:
  \[
  E_{\max}(n)=\max_p v_p(n).
  \]
- Largest prime factor.
- Smallest prime factor.
- Radical:
  \[
  \operatorname{rad}(n)=\prod_{p\mid n}p.
  \]
- Divisor count:
  \[
  \tau(n)=\prod_p(v_p(n)+1).
  \]
- Square-free indicator.
- Prime indicator.

For \(n=1\), define \(\Omega(1)=0\), \(\omega(1)=0\), \(E_{\max}(1)=0\), \(S_2(1)=0\), \(\operatorname{rad}(1)=1\), \(\tau(1)=1\). Largest and smallest prime factors are undefined and should be represented as null/None. The square-free indicator for 1 is true; the prime indicator is false.

## 5. Factorisation fingerprint

A future-facing but desirable early feature is a compact visual encoding of prime factorisation.

Requirements:
- A consistent visual identity for each prime coordinate.
- Exponents must be distinguishable from distinct prime factors.
- The encoding must not rely on colour alone; shape, count, label or pattern should provide a secondary cue.
- The same prime must have the same identity throughout a view.
- The user can inspect the exact factorisation on selection or hover.
- The encoding should remain legible at cell sizes supported by the UI.

Possible encodings include repeated marks, nested shapes, small bars or a compact prime/exponent glyph sequence. Do not assume that one encoding is final. Prototype and compare alternatives.

## 6. Multiple aligned bands

The user can add, remove, reorder and configure bands.

Each band has:
- Stable band identifier.
- Descriptor identifier and version, or structural property identifier.
- Parameters, if applicable.
- Visual encoding type.
- Colour scale or symbol mapping.
- Optional legend.
- Visibility setting.

All bands in a landscape use the same integer viewport and cell-to-integer mapping.

Changing a descriptor in one band must not silently change another band.

## 7. Navigation and zoom

The number of columns is an analytical layout parameter. The user can adjust
it directly or with the mouse wheel over a landscape grid. Reflowing the grid
must preserve the exact integer range, descriptor values, and selected integer.
Comparison mode presents the same range in at least two geometries, sharing
bands, scales, and selection while showing each arrangement's own row/column
position.

Required:
- Navigate to a specified start integer.
- Set a finite visible range or range length.
- Move forwards/backwards by a page or chosen interval.
- Scroll through adjacent integers.
- Zoom in/out.
- Preserve alignment between bands.

Zoom levels are presentation modes, not mathematical scope changes:

### Overview
Aggregate or summarise cells when rendering every individual cell would be counterproductive. Any aggregation must disclose its method and the integer interval represented by each aggregate.

### Cell view
Show individual integer cells with compact property encodings. Numeric labels may be hidden when they cannot fit.

### Detail view
Show individual cells, integer labels, richer factorisation graphics and detailed hover/selection information.

The application must not imply that an aggregate cell represents one integer.

## 8. Interaction

### Hover
Where supported, show the integer and the band's exact descriptor value. For factorisation views, show the exact factorisation or a concise preview.

### Selection
Selecting a cell identifies its integer. A selection should be available to the shared application selection service and open the integer inspector.

### Range selection
The user can select a contiguous range. The system returns exact integer bounds. If non-contiguous selection is later supported, preserve the selected set explicitly.

### Inspector
The first release inspector should show:
- Integer.
- Prime factorisation.
- Sparse valuation coordinates.
- Initial descriptor values.
- Links or controls to navigate to predecessor and successor.

### Synchronisation
Selection in one band should identify the same integer in every other band.

## 9. Colour and scale semantics

The user must be able to distinguish:
- A descriptor's exact value.
- The visual mapping applied to that value.

Provide a legend and disclose whether a colour scale is:
- Linear.
- Discrete/category-based.
- Logarithmic, if supported.
- User-defined.

For discrete integer-valued descriptors, a discrete palette or clearly defined bins may be more appropriate than a continuous gradient.

Do not silently rescale colours in a way that makes comparisons between saved views misleading. Save scale parameters in the view definition. If automatic scaling is used, disclose its range and allow it to be fixed.

Missing or undefined values need a distinct visual treatment and legend entry.

## 10. Performance and rendering

The viewport is finite, but it may cover a large range.

Do not attempt to create a separate heavyweight UI object for every integer in a huge dataset if a more efficient renderer is available.

Use viewport-based data preparation and rendering. Fetch or calculate only the values needed for the current viewport and visible bands, using caches where appropriate.

When zoomed out, aggregate. When zoomed in, reveal detail.

Do not set arbitrary hard-coded maximum integer ranges or computation times. The application may offer optional user-configured limits and must respect available machine resources.

Long-running data preparation should provide progress and cancellation when appropriate.

## 11. Saved view

A saved landscape view should record:
- View name and description.
- Integer viewport.
- Layout settings.
- Ordered bands.
- Descriptor IDs and versions.
- Descriptor parameters.
- Visual encoding and palette settings.
- Scale mode and scale bounds.
- Zoom/detail mode.
- Application/specification version.

A saved view is a reproducible configuration, not a copy of all underlying mathematical data.

Saved-view persistence is not implemented in the current MVP. A future saved
view must include the inclusive range, column count, ordered descriptor bands,
and each band's visual encoding and scale settings; row count is derived.

## 12. Export

First release:
- Export visible-range data to CSV.
- Export view configuration to JSON.
- Image export where supported by the chosen renderer.

Exported data must include integer values and exact descriptor values, not just colours.

## 13. Acceptance criteria

Release 0.1 is acceptable when:

1. The application launches locally and opens in a browser.
2. A finite integer range can be displayed as ordered cells.
3. At least the squared shell rank, total multiplicity and distinct-prime count can be selected as bands.
4. Two or more bands remain perfectly aligned.
5. The colour legend correctly maps to exact descriptor values.
6. Selecting a cell identifies the correct integer.
7. The inspector displays the correct factorisation and initial descriptor values.
8. Navigation changes the viewport correctly, without off-by-one errors.
9. A saved view can be reloaded with the same settings.
10. CSV and JSON exports reproduce the view's range and configuration.
11. Automated tests cover integer-to-cell mapping, descriptor values, range boundaries and selection.
12. The application works without an internet connection after installation.
