# Testing and Research Integrity

## 1. Testing philosophy

Mathematical correctness is more important than visual polish. Every mathematical function needs tests independent of the UI.

## 2. Unit tests

Examples:
- Factorisation reconstructs the original integer.
- Every factor is prime.
- Exponents are positive.
- Factorisation is canonical and ordered.
- Valuation vector matches factorisation.
- Descriptor edge cases for 1 are correct.
- Descriptor calculations match independently computed examples.
- Sparse distance calculations match direct calculations on small finite coordinate vectors.

## 3. Mathematical identity tests

Test the consecutive-integer identity:
\[
\|X(n+1)-X(n)\|_2^2=S_2(n)+S_2(n+1).
\]

Test over a substantial finite range and include targeted cases involving primes, prime powers and composite integers.

Computational tests provide evidence that an implementation behaves as expected over tested inputs. They do not prove a universal theorem.

## 4. Landscape tests

- Cell-to-integer mapping is exact.
- First and last cells map to correct viewport bounds.
- Row/column transitions have no off-by-one errors.
- All bands use the same integer mapping.
- Descriptor values are attached to the correct integer.
- Colour/encoding mapping is deterministic for fixed settings.
- Undefined values have explicit rendering.
- Selection maps back to the correct integer or interval.
- Zoom/aggregation metadata accurately states the represented range.
- Saved view round-trips preserve settings.

## 5. Integration tests

Test the complete path:
integer range → factorisation → descriptor values → landscape view model → selection/inspection → export.

## 6. Performance tests

Benchmark representative viewport sizes and numbers of bands. Record machine, Python version, dependencies, range size and rendering method.

Do not impose arbitrary universal limits based on one development machine. Use benchmarks to guide implementation and expose optional user settings.

## 7. Research status classifications

Every research result should be classified as one of:
- Established prior art.
- Independently derived mathematical result.
- Computational observation.
- Conjecture.
- Unverified hypothesis.

Do not describe a computational observation as a proof.

Prior-art entries require full bibliographic citations and, where available, DOI, arXiv identifier or stable URL.

## 8. Reproducibility

Record:
- Dataset and coverage.
- Scope.
- Descriptor IDs and versions.
- Parameters.
- Algorithm/software version.
- Experiment definition.
- Output data or reproducible result reference.

Saved visualisations must retain the exact visual scale and encoding configuration used.
