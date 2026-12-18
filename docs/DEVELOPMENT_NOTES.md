# Integer Landscape development observations

## Demonstration range 1–1,000

The default three aligned bands are S₂(n), Ω(n), and ω(n). In this finite
rendering, 64 appears as a single-prime-coordinate cell with values
S₂(64)=36, Ω(64)=6, and ω(64)=1; 30 appears with S₂(30)=3, Ω(30)=3, and
ω(30)=3. These are sample values used to check hover and inspector output,
not new mathematical results or evidence for a conjecture.

No broader research conclusion was drawn during the UI implementation.

## Geometry comparison: 1–1,000

With the same range and descriptors, integer 64 occupies row/column positions
(4, 16), (3, 14), and (2, 14) in 16-, 25-, and 50-column layouts respectively
(one-based coordinates). The final row is incomplete only in the 16-column
layout. These are consequences of row-major placement; apparent alignments
that move when columns change are display patterns, not mathematical evidence.
