"""Viewport, band-grid, and scale models for Integer Landscape data."""

from dataclasses import dataclass
from fractions import Fraction
from math import isfinite
from typing import Any, Mapping, Sequence


@dataclass(frozen=True)
class IntegerViewport:
    """Finite row-major viewport over consecutive positive integers."""

    start: int
    columns: int
    rows: int
    range_end: int | None = None

    def __post_init__(self) -> None:
        for name, value in (
            ("start", self.start),
            ("columns", self.columns),
            ("rows", self.rows),
        ):
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{name} must be an integer")
            if value < 1:
                raise ValueError(f"{name} must be positive")
        if self.range_end is not None:
            if isinstance(self.range_end, bool) or not isinstance(self.range_end, int):
                raise TypeError("range_end must be an integer")
            if self.range_end < self.start:
                raise ValueError("range_end must not precede start")
            if self.range_end > self.start + self.columns * self.rows - 1:
                raise ValueError("range_end exceeds the grid capacity")
            if self.rows != row_count_for_range(
                self.start, self.range_end, self.columns
            ):
                raise ValueError("rows must be derived from range and columns")

    @classmethod
    def for_range(
        cls, start: int, end: int, columns: int
    ) -> "IntegerViewport":
        """Create a grid for an inclusive integer range and column count."""
        return cls(start, columns, row_count_for_range(start, end, columns), end)

    @property
    def count(self) -> int:
        return self.end - self.start + 1

    @property
    def end(self) -> int:
        if self.range_end is not None:
            return self.range_end
        return self.start + self.columns * self.rows - 1

    def integer_at(self, row: int, column: int) -> int | None:
        """Return the integer in a cell, or None for final-row padding."""
        self._validate_cell(row, column)
        integer = self.start + row * self.columns + column
        return integer if integer <= self.end else None

    def cell_for(self, n: int) -> tuple[int, int]:
        """Return the zero-based (row, column) containing n."""
        if isinstance(n, bool) or not isinstance(n, int):
            raise TypeError("n must be an integer")
        if n < self.start or n > self.end:
            raise ValueError(f"{n} is outside viewport [{self.start}, {self.end}]")
        offset = n - self.start
        return divmod(offset, self.columns)

    def contains(self, n: int) -> bool:
        return self.start <= n <= self.end

    def with_columns(self, columns: int) -> "IntegerViewport":
        """Reflow the same inclusive range into a different grid width."""
        return IntegerViewport.for_range(self.start, self.end, columns)

    def page_forward(self, coverage_end: int | None = None) -> "IntegerViewport":
        """Move forward by exactly one viewport without crossing coverage."""
        new_start = self.start + self.count
        if coverage_end is not None and self.end >= coverage_end:
            return self
        if self.range_end is None:
            return IntegerViewport(new_start, self.columns, self.rows)
        return IntegerViewport.for_range(
            new_start, new_start + self.count - 1, self.columns
        )

    def page_backward(self) -> "IntegerViewport":
        """Move backward by one viewport, clamped to integer 1."""
        new_start = max(1, self.start - self.count)
        if self.range_end is None:
            return IntegerViewport(new_start, self.columns, self.rows)
        return IntegerViewport.for_range(
            new_start, new_start + self.count - 1, self.columns
        )

    def jump(self, n: int) -> "IntegerViewport":
        """Keep viewport dimensions and move its start to n."""
        if isinstance(n, bool) or not isinstance(n, int):
            raise TypeError("jump target must be an integer")
        if n < 1:
            raise ValueError("jump target must be positive")
        if self.range_end is None:
            return IntegerViewport(n, self.columns, self.rows)
        return IntegerViewport.for_range(n, n + self.count - 1, self.columns)

    def clipped_end(self, coverage_end: int) -> int:
        """Return the final represented integer within dataset coverage."""
        return min(self.end, coverage_end)

    def _validate_cell(self, row: int, column: int) -> None:
        if isinstance(row, bool) or not isinstance(row, int):
            raise TypeError("row must be an integer")
        if isinstance(column, bool) or not isinstance(column, int):
            raise TypeError("column must be an integer")
        if not 0 <= row < self.rows or not 0 <= column < self.columns:
            raise ValueError("grid cell is outside viewport dimensions")


@dataclass(frozen=True)
class NumericScale:
    """Automatic or explicit linear scale bounds for a numeric band."""

    mode: str = "auto"
    minimum: float | None = None
    maximum: float | None = None

    def __post_init__(self) -> None:
        if self.mode not in {"auto", "fixed"}:
            raise ValueError("scale mode must be 'auto' or 'fixed'")
        if self.mode == "fixed":
            if self.minimum is None or self.maximum is None:
                raise ValueError("fixed scales require both bounds")
            if not _is_finite_number(self.minimum) or not _is_finite_number(
                self.maximum
            ):
                raise ValueError("scale bounds must be finite")
            if self.minimum >= self.maximum:
                raise ValueError("minimum scale bound must be less than maximum")


def normalise_numeric_values(
    values: Sequence[int | float | None], scale: NumericScale = NumericScale()
) -> tuple[tuple[float | None, ...], float, float]:
    """Return normalized values and the actual bounds used by a band."""
    present = [value for value in values if value is not None]
    if not present:
        return tuple(None for _ in values), 0.0, 1.0
    if not all(_is_finite_number(value) for value in present):
        raise TypeError("numeric scale values must be finite numbers or None")

    if scale.mode == "fixed":
        minimum = scale.minimum
        maximum = scale.maximum
    else:
        minimum = min(present)
        maximum = max(present)
        if minimum == maximum:
            midpoint = tuple(
                None if value is None else 0.5 for value in values
            )
            return midpoint, minimum, maximum

    normalised = tuple(
        None if value is None else _normalise(value, minimum, maximum)
        for value in values
    )
    return normalised, minimum, maximum


def build_band_grid(
    viewport: IntegerViewport,
    rows: Mapping[int, Mapping[str, Any]],
    column: str,
) -> tuple[tuple[Any, ...], ...]:
    """Build a row-major band matrix aligned to the viewport.

    Integers beyond loaded dataset coverage are represented by None rather
    than by a fabricated descriptor value.
    """
    grid = []
    for row_index in range(viewport.rows):
        row_values = []
        for column_index in range(viewport.columns):
            n = viewport.integer_at(row_index, column_index)
            row = None if n is None else rows.get(n)
            row_values.append(None if row is None else row.get(column))
        grid.append(tuple(row_values))
    return tuple(grid)


def row_count_for_range(start: int, end: int, columns: int) -> int:
    """Calculate how many grid rows are needed for an inclusive range."""
    if start < 1 or end < start or columns < 1:
        raise ValueError("range and columns must describe positive integers")
    count = end - start + 1
    return count // columns + (1 if count % columns else 0)


def _is_finite_number(value: object) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return True if isinstance(value, int) else isfinite(value)


def _normalise(value: int | float, minimum: int | float, maximum: int | float) -> float:
    if all(isinstance(item, int) for item in (value, minimum, maximum)):
        ratio = float(Fraction(value - minimum, maximum - minimum))
    else:
        ratio = (value - minimum) / (maximum - minimum)
    return max(0.0, min(1.0, ratio))
