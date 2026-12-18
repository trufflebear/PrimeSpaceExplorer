"""Initial stable PrimeSpace descriptors."""

from .model import Descriptor, OutputType


def _omega(n, math_api, parameters):
    return len(math_api.factorisation(n))


def _big_omega(n, math_api, parameters):
    return sum(exponent for _, exponent in math_api.factorisation(n))


def _max_exponent(n, math_api, parameters):
    return max((exponent for _, exponent in math_api.factorisation(n)), default=0)


def _squared_shell_rank(n, math_api, parameters):
    return math_api.squared_shell_rank(n)


def _radical(n, math_api, parameters):
    return math_api.radical(n)


def _divisor_count(n, math_api, parameters):
    return math_api.divisor_count(n)


def _largest_prime(n, math_api, parameters):
    return math_api.largest_prime_factor(n)


def _smallest_prime(n, math_api, parameters):
    return math_api.smallest_prime_factor(n)


def _prime_indicator(n, math_api, parameters):
    return math_api.is_prime(n)


def _square_free(n, math_api, parameters):
    return all(exponent == 1 for _, exponent in math_api.factorisation(n))


def _mobius(n, math_api, parameters):
    return math_api.mobius(n)


def _euler_totient(n, math_api, parameters):
    return math_api.euler_totient(n)


BUILTIN_DESCRIPTORS = (
    Descriptor(
        "prime.omega",
        "Distinct prime factors",
        "Number of distinct prime factors, ω(n).",
        "1.0.0",
        OutputType.INTEGER,
        "omega",
        _omega,
        ("factorisation",),
    ),
    Descriptor(
        "prime.big-omega",
        "Prime multiplicity",
        "Total number of prime factors counted with multiplicity, Ω(n).",
        "1.0.0",
        OutputType.INTEGER,
        "Omega",
        _big_omega,
        ("factorisation",),
    ),
    Descriptor(
        "prime.max-exponent",
        "Maximum prime exponent",
        "Largest exponent in the canonical prime factorisation.",
        "1.0.0",
        OutputType.INTEGER,
        "max_exponent",
        _max_exponent,
        ("factorisation",),
    ),
    Descriptor(
        "prime.s2",
        "Squared shell rank",
        "Sum of squared prime valuations, S₂(n).",
        "1.0.0",
        OutputType.INTEGER,
        "S2",
        _squared_shell_rank,
        ("factorisation",),
    ),
    Descriptor(
        "prime.radical",
        "Radical",
        "Product of the distinct prime factors; rad(1)=1.",
        "1.0.0",
        OutputType.INTEGER,
        "radical",
        _radical,
        ("factorisation",),
    ),
    Descriptor(
        "prime.tau",
        "Divisor count",
        "Number of positive divisors, τ(n).",
        "1.0.0",
        OutputType.INTEGER,
        "tau",
        _divisor_count,
        ("factorisation",),
    ),
    Descriptor(
        "prime.largest-prime-factor",
        "Largest prime factor",
        "Largest prime factor; undefined for 1.",
        "1.0.0",
        OutputType.INTEGER,
        "largest_prime",
        _largest_prime,
        ("factorisation",),
    ),
    Descriptor(
        "prime.smallest-prime-factor",
        "Smallest prime factor",
        "Smallest prime factor; undefined for 1.",
        "1.0.0",
        OutputType.INTEGER,
        "smallest_prime",
        _smallest_prime,
        ("factorisation",),
    ),
    Descriptor(
        "prime.indicator",
        "Prime indicator",
        "True precisely when n is prime.",
        "1.0.0",
        OutputType.BOOLEAN,
        "is_prime",
        _prime_indicator,
        ("prime-testing",),
    ),
    Descriptor(
        "prime.square-free",
        "Square-free indicator",
        "True when no prime square divides n; true for 1.",
        "1.0.0",
        OutputType.BOOLEAN,
        "square_free",
        _square_free,
        ("factorisation",),
    ),
    Descriptor(
        "prime.mobius",
        "Möbius function",
        "The Möbius function μ(n).",
        "1.0.0",
        OutputType.INTEGER,
        "mobius",
        _mobius,
        ("factorisation",),
    ),
    Descriptor(
        "prime.euler-totient",
        "Euler totient",
        "The number of positive integers at most n that are coprime to n.",
        "1.0.0",
        OutputType.INTEGER,
        "euler_totient",
        _euler_totient,
        ("factorisation",),
    ),
)

DEFAULT_DESCRIPTOR_IDS = (
    "prime.omega",
    "prime.big-omega",
    "prime.max-exponent",
    "prime.s2",
    "prime.radical",
    "prime.tau",
    "prime.largest-prime-factor",
    "prime.smallest-prime-factor",
)
