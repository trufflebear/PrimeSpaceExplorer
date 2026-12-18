# PrimeSpaceExplorer — Vision

## 1. Purpose

PrimeSpaceExplorer is a computational and visual research instrument for exploring the arithmetic, geometric and statistical properties of the positive integers represented in prime-coordinate space.

For a positive integer

\[
n=\prod_p p^{v_p(n)},
\]

its valuation vector is

\[
X(n)=(v_2(n),v_3(n),v_5(n),v_7(n),\ldots).
\]

Only finitely many coordinates are non-zero for any individual integer. The integer 1 is the origin.

The project investigates shells, descriptors, equivalence classes, the natural-number successor path, geometric relationships and unexpected arithmetic patterns.

## 2. Product concept

The long-term application has two principal complementary reference systems:

### Atlas
A visual environment for exploring:
- PrimeSpace geometry and projections.
- Shell populations and landscapes.
- Metric and descriptor comparisons.
- Successor paths and transitions.
- Descriptor distributions and correlations.
- Equivalence structures.
- Arithmetic patterns and anomalies.

### Gazetteer
A searchable reference system containing:
- Integer and factorisation.
- Valuation vector.
- Descriptor values.
- Shell classifications.
- Predecessor and successor information.
- Equivalence-class membership.
- Reverse searches by descriptor values or combinations.

The Atlas and Gazetteer are two views over shared mathematical services and data. They must not maintain separate or inconsistent mathematical state.

## 3. First release priority

The first release should make the **Integer Landscape** work well.

The Integer Landscape lays out consecutive integers in a grid of cells. The user selects a range and one or more properties. Each integer is represented by a cell whose appearance encodes the selected property or factorisation structure.

The user should be able to recognise visual patterns, select interesting regions, inspect individual integers and move from visual observations to exact arithmetic data.

The first release should prioritise:
1. A reliable integer/factorisation engine.
2. A configurable integer grid.
3. At least one useful visual encoding for numeric descriptors.
4. Multiple aligned descriptor bands.
5. Integer selection and inspection.
6. Scrolling, range navigation and zoom/detail changes.
7. Saving and reproducing a view configuration.

## 4. Research philosophy

The software is an experimental research instrument. It should help users discover structures they did not already know to seek.

A visual pattern is not automatically a mathematical result. Computational observations, conjectures, independently derived proofs and established prior art must remain clearly distinguished.

Every displayed result should be traceable to its mathematical definition, descriptor version, scope and underlying data.

## 5. Long-term extensibility

The first release must not hardwire the application around shell rank alone. New descriptors, visual encodings and analytical views should be addable without rewriting the core.

Future capabilities include the full Gazetteer, partition analysis, descriptor relationship graphs, successor geometry, experiment comparison, and richer multidimensional projections.
