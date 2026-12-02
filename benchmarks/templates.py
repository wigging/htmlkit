"""Measure building, compiling, and filling repeat() templates."""

from statistics import median
from timeit import repeat
from typing import NamedTuple

from htmlkit import Element, a, each, li, td, tr, ul


class Row(NamedTuple):
    """One table row of item data."""

    id: int
    name: str
    owner: str
    quantity: int
    status: str
    href: str


ROW_COUNT = 50
COLUMN_COUNT = 10
ROWS = [
    Row(index, f"Item {index} & <b>", f"Owner {index % 7}", index * 3, "open", f"/items/{index}")
    for index in range(ROW_COUNT)
]
TUPLES = [tuple(f"cell {row} & {column}" for column in range(COLUMN_COUNT)) for row in range(50)]
GROUPS = [
    (f"Group {index}", [f"Item {index}.{item} & co" for item in range(5)]) for index in range(10)
]
NUMBER = 2_000
REPEAT = 5


def build_row() -> Element:
    """Build the realistic row template with bound children and attributes."""
    return tr(
        td(each.id),
        td(each.name),
        td(each.owner),
        td(each.quantity, class_="number"),
        td(each.status, class_="status " + each.status),
        td(a("Edit", href=each.href)),
    )


ROW = build_row()
ROW.repeat(ROWS[:1])  # Compile and cache the template once.


def build_only() -> object:
    """Build a template element without filling it."""
    return build_row()


def fill_reused() -> str:
    """Fill a template built and compiled once."""
    return str(ROW.repeat(ROWS))


def build_and_fill() -> str:
    """Build, compile, and fill a template on every call."""
    return str(build_row().repeat(ROWS))


def dynamic_columns() -> str:
    """Build a row template from a list of placeholders, then fill it."""
    row = tr(td.repeat([each[column] for column in range(COLUMN_COUNT)]))
    return str(row.repeat(TUPLES))


def nested_lists() -> str:
    """Fill a template whose callback repeats another element per group."""
    group = li(each[0], ul(each(lambda item: li.repeat(item[1]))))
    return str(ul(group.repeat(GROUPS)))


def main() -> None:
    """Report median times for each template scenario."""
    print(f"{REPEAT} repeats of {NUMBER:,} calls; median time per call")
    for name, render in (
        ("build template only", build_only),
        (f"fill reused, {ROW_COUNT} rows", fill_reused),
        (f"build + fill, {ROW_COUNT} rows", build_and_fill),
        (f"dynamic {COLUMN_COUNT} columns", dynamic_columns),
        ("nested lists", nested_lists),
    ):
        seconds = median(repeat(render, number=NUMBER, repeat=REPEAT)) / NUMBER
        print(f"{name:24}: {seconds * 1_000_000:8.2f} µs")


if __name__ == "__main__":
    main()
