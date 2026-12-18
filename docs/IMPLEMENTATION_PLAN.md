# Implementation Plan — PrimeSpaceExplorer 0.1

## Guiding rule

Do not build the entire long-term application in one pass. Implement the Integer Landscape in small, tested increments. Each increment should leave the project runnable and the Git history understandable.

## Phase 0 — Project foundation

- Create a Python project using a `src` layout.
- Establish packaging and development dependencies.
- Configure pytest.
- Add README and documentation.
- Add a minimal application entry point.
- Confirm it launches locally and can be opened in a browser.

Acceptance: clean environment setup, tests run, application launches.

## Phase 1 — Mathematical core

- Prime generation or smallest-prime-factor table.
- Canonical factorisation for positive integers.
- Correct empty factorisation for 1.
- Sparse valuation representation.
- Initial unit tests.

Acceptance: factorise known values, reconstruct inputs, validate primes/exponents and edge cases.

## Phase 2 — Descriptor subsystem

- Descriptor metadata/interface.
- Registry and lookup by stable ID.
- Initial descriptors: Omega, omega, maximum exponent, S2, radical, divisor count, largest/smallest prime factor, square-free and prime indicators.
- Descriptor version and parameter conventions.
- Tests, including n=1.

Acceptance: descriptors can be registered and calculated without changing core or UI code.

## Phase 3 — Landscape data model

- Viewport range model.
- Integer-to-cell mapping.
- Band model.
- Visual encoding metadata.
- Selection mapping.
- Renderer-independent landscape data preparation.

Acceptance: given a range and bands, produce correct aligned data for each integer. Unit-test all boundaries.

## Phase 4 — Renderer spike and first grid

Compare a simple Plotly-based approach with a lightweight canvas/custom component if necessary.

Evaluate:
- Rendering speed at several viewport sizes.
- Number of bands.
- Hover/selection interaction.
- Zoom and pan behaviour.
- Browser portability.
- Ease of packaging and maintenance.

Choose the simplest adequate option. Then render a basic grid with integer labels and one descriptor.

Acceptance: user can see and interact with a correctly ordered integer grid.

## Phase 5 — Multiple bands and encodings

- Add/remove/reorder aligned bands.
- Numeric colour encoding with legend.
- At least one alternative encoding, such as bar/height or symbol.
- Consistent scale configuration.
- Undefined-value treatment.

Acceptance: multiple properties align exactly over the same integers and values can be inspected.

## Phase 6 — Inspector and navigation

- Select integer.
- Display factorisation, valuation and initial descriptor values.
- Navigate to predecessor/successor.
- Change viewport start/end or range length.
- Scroll/page through adjacent ranges.

Acceptance: no off-by-one errors and selection always resolves to the intended integer.

## Phase 7 — Factorisation fingerprint prototype

Prototype at least two candidate compact encodings. Compare legibility, recognisability, colour accessibility and cell-size requirements. Do not over-engineer this before the basic Landscape works.

Acceptance: one chosen encoding can display prime factors and exponents consistently, with exact factorisation available on inspection.

## Phase 8 — Saved views and export

- Save/load view configuration as JSON.
- Export visible data as CSV.
- Export configuration as JSON.
- Add image export if supported by the selected renderer.

Acceptance: a saved view can be reproduced and exported values are exact.

## Phase 9 — Hardening

- Offline operation after installation.
- Error handling and validation.
- Progress/cancellation for genuinely long operations.
- Performance benchmarks.
- Documentation and release notes.

## Explicitly out of scope for 0.1

- Full Gazetteer.
- Full partition relationship engine.
- Complete successor-path analysis suite.
- Infinite enumeration.
- Complex 3D PrimeSpace projections.
- Multi-user or network hosting.
- Cloud services.
- Sophisticated user account system.

These remain future directions. Do not build them prematurely.
