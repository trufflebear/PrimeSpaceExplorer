# Instructions for GitHub Copilot — PrimeSpaceExplorer

You are implementing PrimeSpaceExplorer from the specifications in `/docs`.

## Product goal

The first release is a locally hosted Python web application whose first major feature is the Integer Landscape. The Landscape displays consecutive integers as a grid of cells, with one or more aligned bands representing mathematical descriptors or factorisation structures.

Read these documents before implementation:
1. `README.md`
2. `docs/VISION.md`
3. `docs/ARCHITECTURE.md`
4. `docs/INTEGER_LANDSCAPE_SPEC.md`
5. `docs/MATHEMATICAL_SPEC.md`
6. `docs/DATA_MODEL.md`
7. `docs/TESTING_AND_RESEARCH_INTEGRITY.md`
8. `docs/IMPLEMENTATION_PLAN.md`

## Non-negotiable engineering rules

- Do not write the whole application in one pass.
- Work only on the current implementation-plan phase/task.
- Before changing files, inspect the existing project and identify what already exists.
- Do not overwrite working code or restructure the repository without a clear reason.
- Keep the mathematical core independent of Streamlit, Plotly, storage and browser code.
- Use exact integer arithmetic for integer-valued descriptors.
- Use sparse prime-coordinate representations; never construct an infinite-dimensional vector.
- Handle n=1 explicitly and correctly.
- Do not silently treat undefined values as zero.
- Add automated tests with each mathematical feature.
- Run the relevant tests after each change and report the actual result.
- Do not claim tests pass unless they have been run and passed.
- Keep functions and modules focused and documented.
- Avoid unnecessary dependencies.
- Do not impose arbitrary maximum integer, computation-time or result-count limits. Optional user-configured limits are acceptable.
- A viewport is finite even when the research scope is unbounded.
- Do not imply that finite computational evidence proves a universal mathematical statement.
- Preserve descriptor IDs and versions once published; changing a definition requires a version change.
- Use platform-independent paths and local storage.
- No network service or cloud dependency for normal operation.

## Working protocol

For each task:
1. State the task and relevant acceptance criteria.
2. Inspect the current repository.
3. Propose the smallest file changes.
4. Implement only that increment.
5. Add or update tests.
6. Run tests and report exact results.
7. Summarise changed files and any unresolved issue.
8. Stop before moving to the next substantial phase unless explicitly instructed.

If a specification is ambiguous, identify the ambiguity and propose a minimal decision rather than inventing a hidden assumption.

## First task

Start with Phase 0 of `docs/IMPLEMENTATION_PLAN.md`: establish the Python project foundation and a minimal locally hosted browser application. Do not implement the factorisation engine or Landscape yet. Confirm the environment, launch process and tests.

After Phase 0 is accepted, proceed to Phase 1.
