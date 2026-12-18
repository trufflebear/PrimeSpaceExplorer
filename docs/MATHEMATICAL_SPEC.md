# PrimeSpaceExplorer — Mathematical Definitions

## 1. Domain and factorisation

The base domain is the positive integers:

\[
\mathbb{N}^+=\{1,2,3,\ldots\}.
\]

Every positive integer has a unique prime factorisation:

\[
n=\prod_p p^{v_p(n)}.
\]

For each integer, only finitely many valuations are non-zero.

The factorisation of 1 is empty.

## 2. Valuation vector

\[
X(n)=(v_2(n),v_3(n),v_5(n),v_7(n),\ldots).
\]

The implementation should use a sparse representation containing only non-zero prime/exponent pairs. Do not construct an infinite-dimensional array.

## 3. Initial descriptors

### Total prime multiplicity
\[
\Omega(n)=\sum_p v_p(n).
\]

### Number of distinct prime factors
\[
\omega(n)=\#\{p:v_p(n)>0\}.
\]

### Maximum exponent
\[
E_{\max}(n)=\max_p v_p(n),
\]
with \(E_{\max}(1)=0\).

### Power-sum descriptors
\[
S_k(n)=\sum_p v_p(n)^k,\quad k\geq1.
\]
In particular, \(S_1(n)=\Omega(n)\) and \(S_2(n)\) is the squared shell rank used in the current PrimeSpace work.

### Radical
\[
\operatorname{rad}(n)=\prod_{p\mid n}p,\quad \operatorname{rad}(1)=1.
\]

### Divisor count
\[
\tau(n)=\prod_p(v_p(n)+1),\quad \tau(1)=1.
\]

### Largest and smallest prime factors
\(P^+(n)\) and \(P^-(n)\) are defined for \(n>1\). They are undefined for 1.

### Weighted prime sum
\[
W(n)=\sum_p p\,v_p(n).
\]

### Square-free indicator
True if every prime exponent is at most one. This includes 1.

### Prime indicator
True precisely when \(n>1\) and \(\omega(n)=1\) and \(\Omega(n)=1\).

## 4. Distances

For integers \(a,b\), define coordinate differences:

\[
\delta_p=v_p(a)-v_p(b).
\]

Then:
\[
d_1(a,b)=\sum_p|\delta_p|,
\]
\[
d_2(a,b)=\sqrt{\sum_p\delta_p^2},
\]
\[
d_\infty(a,b)=\max_p|\delta_p|.
\]

Only the union of the finite supports of the two valuation vectors needs to be considered.

For consecutive integers, \(\gcd(n,n+1)=1\), hence their prime supports are disjoint. Therefore:
\[
\|X(n+1)-X(n)\|_2^2=S_2(n)+S_2(n+1).
\]

The cumulative Euclidean successor-path length is:
\[
L_2(N)=\sum_{n=1}^{N-1}\sqrt{S_2(n)+S_2(n+1)}.
\]

## 5. Descriptor equivalence

For a descriptor \(f\), define:
\[
a\sim_f b\iff f(a)=f(b).
\]

The descriptor partitions its domain into equivalence classes. For a finite experiment range, classes are restricted to that range. Do not imply that a class observed in a finite range is globally complete.

For multiple descriptors \(f_1,\ldots,f_m\), the joint signature is:
\[
F(n)=(f_1(n),\ldots,f_m(n)).
\]

Equality of joint signatures defines the common refinement of the individual partitions.

## 6. Numerical conventions

- Integer-valued descriptors should remain exact integers.
- Do not use floating-point values for exact integer descriptors.
- Undefined values are represented explicitly, not silently converted to zero.
- Floating-point calculations such as Euclidean distances should document precision and comparison tolerances.
- Descriptor definitions and versions must be stable and recorded.
- Every displayed value must be traceable to the definition used.
