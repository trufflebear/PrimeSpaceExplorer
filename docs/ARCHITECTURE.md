# PrimeSpaceExplorer — Architecture

## 1. Architectural principles

- Local-first application. No remote server or cloud service is required.
- Browser-based UI served by a local process.
- Mathematical core independent of UI and storage.
- Descriptors are pluggable and versioned.
- Dataset scope, available data and experiment scope are distinct concepts.
- Long-running work should support progress, cancellation and checkpointing where appropriate.
- Do not impose arbitrary software ceilings on time, dataset size or result count. Optional user-configured limits are permitted.
- Avoid premature abstraction and unnecessary dependencies.

## 2. Proposed logical layers

1. **Mathematical core** — primes, factorisation, valuation vectors, arithmetic and norms.
2. **Descriptor subsystem** — descriptor definitions, implementations, parameters and registry.
3. **Data services** — shared calculation identity, persistent results, cache,
   dataset generation and retrieval.
4. **Analysis services** — partitions, statistics, successor analysis and comparisons.
5. **Application services** — scope, selection, experiments, jobs and saved views.
6. **Presentation** — Integer Landscape, Atlas, Gazetteer and navigation.

Dependencies should point inward. The mathematical core must not import Streamlit, Plotly, SQLite or UI modules.

## 3. Proposed repository layout

```text
PrimeSpaceExplorer/
├── README.md
├── pyproject.toml
├── .gitignore
├── docs/
│   ├── VISION.md
│   ├── ARCHITECTURE.md
│   ├── INTEGER_LANDSCAPE_SPEC.md
│   ├── MATHEMATICAL_SPEC.md
│   ├── DATA_MODEL.md
│   ├── TESTING_AND_RESEARCH_INTEGRITY.md
│   ├── DECISIONS.md
│   └── IMPLEMENTATION_PLAN.md
├── copilot/
│   └── BUILD_INSTRUCTIONS.md
├── src/
│   └── primespace/
│       ├── __init__.py
│       ├── core/
│       ├── descriptors/
│       ├── calculations/
│       ├── landscape/
│       ├── data/
│       ├── application/
│       └── ui/
├── tests/
│   ├── core/
│   ├── descriptors/
│   ├── landscape/
│   └── application/
├── experiments/
│   └── definitions/
└── data/
    └── .gitkeep
```

This is a target structure, not an instruction to create empty modules for every future capability immediately. Create modules when there is working functionality to put in them.

## 4. First-release module responsibilities

### `core`
- Prime generation and smallest-prime-factor support.
- Integer factorisation.
- Sparse valuation vectors.
- Basic arithmetic and distance operations.

### `descriptors`
- Descriptor metadata and interface.
- Registry and lookup.
- Initial standard descriptors.
- Descriptor versioning and validation.

### `landscape`
- Integer range and viewport model.
- Grid layout and visible-cell calculations.
- Visual encoding specifications.
- Band definitions.
- Data preparation for rendering.
- Selection mapping between screen cells and integers.

### `data`
- Dataset metadata and coverage.
- Optional local persistence and cache.
- Import/export boundaries.

### `application`
- Shared selection state.
- Scope and viewport state.
- Saved view/experiment definitions.
- Progress and cancellation coordination.

### `ui`
- Local web application.
- Integer Landscape page.
- Integer inspector.
- Controls and visual rendering.

## 5. UI technology

Initial candidate: Streamlit for the local web application. Plotly is a candidate for interactive charts and exploratory plots.

The Integer Landscape MVP uses Streamlit and Plotly WebGL square-marker
traces. The renderer comparison and selection rationale are recorded in
`docs/RENDERING_DECISION.md`.

Do not assume Plotly is necessarily the best renderer for a dense, cell-based Integer Landscape. Before committing, perform a small rendering spike comparing:
- Plotly heatmap or equivalent cell rendering.
- A lightweight custom HTML/JavaScript canvas component if needed.

The mathematical and landscape data-preparation layers must remain renderer-independent. Choose the simplest approach that meets interaction, performance, accessibility and portability requirements.

## 6. State model

At minimum, distinguish:

- **Research scope:** finite or unbounded mathematical domain.
- **Dataset coverage:** what has actually been generated or stored.
- **Viewport:** the finite range currently visible in the Landscape.
- **Experiment scope:** the range and parameters used by a particular investigation.
- **Selection:** selected integer(s), range(s), descriptor value(s) or classes.
- **View configuration:** bands, encodings, ordering, zoom and display options.

Atlas and Gazetteer should eventually share selection and experiment services. The first release only needs the shared selection and inspector foundations needed by the Integer Landscape.

## 7. Local operation and portability

The application should run on the user's computer and open in a standard browser. No external service is required for normal operation.

Keep paths and configuration platform-independent. Do not assume Windows-specific locations. Store user data separately from source code where practical. Packaging for non-developer users is a later concern, but avoid design choices that prevent it.

## 8. Computation management

Do not impose an arbitrary default maximum computation time, dataset size or result count.

For operations that may be long-running, provide appropriate progress reporting and cancellation. Checkpoint/resume should be added where the cost and nature of the computation justify it.

An unbounded mathematical scope does not mean a program can enumerate infinitely many integers. Each executable operation must have a finite request, a stopping condition, an analytical solution, or an explicitly ongoing search. Communicate non-termination honestly.

The initial persistent calculation store is a local SQLite file accessed only
through `primespace.calculations.CalculationService`. Its immutable records
are shared by dataset generation, the Integer Landscape, and future series
and experiment services. The store is local user data, not a dataset export;
CSV remains the portable dataset format and JSONL is the record interchange
format. See `docs/CALCULATIONS.md` for the identity, integrity, and recovery
contract.
