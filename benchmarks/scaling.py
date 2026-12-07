"""Compare how htmlkit and Jinja scale with table length and tree shape."""

import tracemalloc
from collections.abc import Callable
from functools import partial
from statistics import median
from timeit import repeat
from typing import NamedTuple

from jinja2 import Environment

from htmlkit import Element, a, div, each, p, table, tbody, td, tr

ROW_COUNTS = (10, 100, 1_000, 10_000)
# Trees with 4,096 leaves, from one wide level to a binary tree 12 levels deep.
TREE_SHAPES = ((4_096, 1), (64, 2), (16, 3), (8, 4), (4, 6), (2, 12))
ROW_WORK = 100_000
TREE_NUMBER = 20
REPEAT = 5
LEAF = "Leaf & <text>"
ESCAPED_LEAF = "Leaf &amp; &lt;text&gt;"


class Row(NamedTuple):
    """One table row."""

    id: int
    name: str
    email: str
    href: str


ROWS = [
    Row(
        index,
        f"Person {index} & <team>",
        f"person{index}@example.com",
        f"/people/{index}?tab=edit&x=1",
    )
    for index in range(max(ROW_COUNTS))
]
ROW = tr(td(each.id), td(each.name), td(each.email), td(a("Edit", href=each.href)))
ENVIRONMENT = Environment(autoescape=True)
TABLE_TEMPLATE = ENVIRONMENT.from_string(
    "<table><tbody>{% for row in rows %}<tr><td>{{ row.id }}</td><td>{{ row.name }}</td>"
    '<td>{{ row.email }}</td><td><a href="{{ row.href }}">Edit</a></td></tr>'
    "{% endfor %}</tbody></table>"
)
TREE_TEMPLATE = ENVIRONMENT.from_string(
    "{% for node in [tree] recursive %}{% if node is string %}<p>{{ node }}</p>"
    "{% else %}<div>{{ loop(node) }}</div>{% endif %}{% endfor %}"
)

type Tree = str | list[Tree]


def render_table(rows: list[Row]) -> str:
    """Render a table by building every row and cell element."""
    return str(
        table(
            tbody(
                [
                    tr(td(row.id), td(row.name), td(row.email), td(a("Edit", href=row.href)))
                    for row in rows
                ]
            )
        )
    )


def render_table_repeat(rows: list[Row]) -> str:
    """Render a table by filling a row template prepared once."""
    return str(table(tbody(ROW.repeat(rows))))


def build_tree(branching: int, depth: int) -> Tree:
    """Return nested lists with branching children per level and string leaves."""
    if not depth:
        return LEAF
    return [build_tree(branching, depth - 1) for _ in range(branching)]


def render_tree(node: Tree) -> str:
    """Render a tree recursively, as a component that calls child components."""
    return str(_tree(node))


def _tree(node: Tree) -> Element:
    """Build the element for one node and, through recursion, its children."""
    if type(node) is str:
        return p(node)
    return div([_tree(child) for child in node])


def _expected_table(rows: list[Row]) -> str:
    """Assemble the expected table with hand-escaped text."""
    cells = "".join(
        f"<tr><td>{row.id}</td><td>Person {row.id} &amp; &lt;team&gt;</td>"
        f'<td>{row.email}</td><td><a href="/people/{row.id}?tab=edit&amp;x=1">Edit</a></td></tr>'
        for row in rows
    )
    return f"<table><tbody>{cells}</tbody></table>"


def _expected_tree(branching: int, depth: int) -> str:
    """Assemble the expected tree HTML level by level."""
    html = f"<p>{ESCAPED_LEAF}</p>"
    for _ in range(depth):
        html = "<div>" + html * branching + "</div>"
    return html


def _measure(render: Callable[[], str], number: int, expected: str) -> tuple[float, float]:
    """Return the median seconds and peak traced KiB of one render."""
    seconds = median(repeat(render, number=number, repeat=REPEAT)) / number
    peaks = []
    for _ in range(REPEAT):
        tracemalloc.start()
        try:
            rendered = render()
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        assert rendered == expected
        peaks.append(peak)
        del rendered
    return seconds, median(peaks) / 1024


def main() -> None:
    """Validate output and report time and peak memory for each size and shape."""
    print(f"Median time over {REPEAT} repeats; peak memory: median of {REPEAT} single renders.")
    print("Inputs, Jinja compilation, and validation excluded; autoescaping enabled.")

    print(f"\nTable rows: {ROW_WORK:,} rows rendered per repeat")
    print(f"{'':21} | {'htmlkit':^25} | {'htmlkit repeat':^25} | {'Jinja':^25}")
    print(
        f"{'Rows':>8} {'Output KB':>12} | " + " | ".join([f"{'µs/row':>12} {'Peak KiB':>12}"] * 3)
    )
    for count in ROW_COUNTS:
        rows = ROWS[:count]
        expected = _expected_table(rows)
        renderers = (
            partial(render_table, rows),
            partial(render_table_repeat, rows),
            partial(TABLE_TEMPLATE.render, rows=rows),
        )
        for render in renderers:
            assert render() == expected
        number = ROW_WORK // count
        results = []
        for render in renderers:
            seconds, peak = _measure(render, number, expected)
            results.append(f"{seconds / count * 1_000_000:12.3f} {peak:12.1f}")
        print(f"{count:8,} {len(expected.encode()) / 1_000:12.1f} | " + " | ".join(results))

    print(f"\nTree shapes: 4,096 leaves, {TREE_NUMBER} renders per repeat")
    print(f"{'':40} | {'htmlkit':^25} | {'Jinja':^25}")
    print(
        f"{'Branching':>9} {'Depth':>6} {'Elements':>10} {'Output KB':>12} | "
        + " | ".join([f"{'µs/render':>12} {'Peak KiB':>12}"] * 2)
    )
    for branching, depth in TREE_SHAPES:
        tree = build_tree(branching, depth)
        expected = _expected_tree(branching, depth)
        renderers = (partial(render_tree, tree), partial(TREE_TEMPLATE.render, tree=tree))
        for render in renderers:
            assert render() == expected
        elements = sum(branching**level for level in range(depth + 1))
        results = []
        for render in renderers:
            seconds, peak = _measure(render, TREE_NUMBER, expected)
            results.append(f"{seconds * 1_000_000:12.2f} {peak:12.1f}")
        print(
            f"{branching:9,} {depth:6} {elements:10,} {len(expected.encode()) / 1_000:12.1f} | "
            + " | ".join(results)
        )


if __name__ == "__main__":
    main()
