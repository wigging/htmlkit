"""Compare the keyword, chained call, and subscript forms of building an element."""

from statistics import median
from timeit import repeat

from htmlkit import div, p, span

ITEM_COUNT = 100
NUMBER = 1_000
REPEAT = 5
ITEMS = [(f"item-{index}", f"Item {index} & <more>") for index in range(ITEM_COUNT)]
# Prepared children, so the element variants time only how the children are passed.
CHILDREN = (span("Name"), span("Price"), span("Stock"))
FIRST, SECOND, THIRD = CHILDREN


def text_keywords() -> str:
    """Render paragraphs with the text first and the attributes as keywords."""
    return str(div([p(text, class_="intro", id=id_) for id_, text in ITEMS]))


def text_chained() -> str:
    """Render paragraphs with the attributes first and the text in a second call."""
    return str(div([p(class_="intro", id=id_)(text) for id_, text in ITEMS]))


def text_subscript() -> str:
    """Render paragraphs with the attributes first and the text in square brackets."""
    return str(div([p(class_="intro", id=id_)[text] for id_, text in ITEMS]))


def elements_keywords() -> str:
    """Render divs with three children first and the attributes as keywords."""
    return str(div([div(FIRST, SECOND, THIRD, class_="row", id=id_) for id_, _ in ITEMS]))


def elements_chained() -> str:
    """Render divs with the attributes first and three children in a second call."""
    return str(div([div(class_="row", id=id_)(FIRST, SECOND, THIRD) for id_, _ in ITEMS]))


def elements_subscript() -> str:
    """Render divs with the attributes first and three children in square brackets."""
    return str(div([div(class_="row", id=id_)[FIRST, SECOND, THIRD] for id_, _ in ITEMS]))


def bare_keywords() -> str:
    """Render paragraphs with text and no attributes in a single call."""
    return str(div([p(text) for _, text in ITEMS]))


def bare_chained() -> str:
    """Render paragraphs with an empty call followed by a call with the text."""
    return str(div([p()(text) for _, text in ITEMS]))


def bare_subscript() -> str:
    """Render paragraphs with text in square brackets and no attributes."""
    return str(div([p[text] for _, text in ITEMS]))


def _escape(value: str) -> str:
    """Escape text by hand, independently of markupsafe."""
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _expected(tag: str, class_: str | None, content: str | None) -> str:
    """Assemble the expected elements, using each item's escaped text without content."""
    elements = []
    for id_, text in ITEMS:
        attributes = f' class="{class_}" id="{id_}"' if class_ else ""
        elements.append(f"<{tag}{attributes}>{content or _escape(text)}</{tag}>")
    return "<div>" + "".join(elements) + "</div>"


def main() -> None:
    """Validate every form against the expected HTML and report median rendering times."""
    children = "".join(f"<span>{name}</span>" for name in ("Name", "Price", "Stock"))
    variants = (
        (
            "Text, two attributes",
            (text_keywords, text_chained, text_subscript),
            _expected("p", "intro", None),
        ),
        (
            "Three elements, two attributes",
            (elements_keywords, elements_chained, elements_subscript),
            _expected("div", "row", children),
        ),
        (
            "Text, no attributes",
            (bare_keywords, bare_chained, bare_subscript),
            _expected("p", None, None),
        ),
    )
    for _, renders, expected in variants:
        for render in renders:
            assert render() == expected

    print(
        f"{REPEAT} repeats of {NUMBER:,} renders of {ITEM_COUNT} elements; median time per render"
    )
    print("Input and child preparation excluded; every form renders identical HTML.")
    print(f"\n{'Variant':32}{'Keywords':>14}{'Chained call':>14}{'Subscript':>14}")
    for name, renders, _ in variants:
        timings = [
            median(repeat(render, number=NUMBER, repeat=REPEAT)) / NUMBER * 1_000_000
            for render in renders
        ]
        print(f"{name:32}" + "".join(f"{timing:11.2f} µs" for timing in timings))


if __name__ == "__main__":
    main()
