# Example community descriptors

These files demonstrate the public API from `primespace.descriptors` and
`primespace.math`. They are discovered from the local `extensions` directory
and can also be loaded from any directory passed to the generator.

- `factorisation_shape.py` demonstrates a categorical descriptor based on the
  canonical factorisation.
- `successor_distance.py` combines sparse valuation vectors and the public L2
  distance operation.

Python extensions are trusted executable code. Loading an extension executes
it on your computer. The initial extension mechanism does not sandbox or
isolate extension code; only load code you trust.
