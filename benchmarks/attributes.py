"""Compare keyword attribute rendering in htmlkit with a compiled Jinja template."""

from statistics import median
from timeit import repeat
from typing import NamedTuple

from jinja2 import Environment

from htmlkit import a, div, input_

ITEM_COUNT = 100
# More generated attribute names than htmlkit caches, so later new names miss the cache.
CACHE_FILL = 2_000
CACHE_FULL = "Eight from dict, cache full"
NUMBER = 1_000
REPEAT = 5
ENVIRONMENT = Environment(autoescape=True)


class Link(NamedTuple):
    """One link with string attribute values that need escaping."""

    id: str
    href: str
    title: str
    text: str


class Field(NamedTuple):
    """One number input with attribute values of every supported type."""

    name: str
    value: int
    step: float
    required: bool
    disabled: bool
    placeholder: str | None


LINKS = [
    Link(
        f"link-{index}",
        f"/items/{index}?sort=name&page={index % 5}",
        f'Open "Item {index}" & details',
        f"Item {index} <new>",
    )
    for index in range(ITEM_COUNT)
]
FIELDS = [
    Field(
        f"quantity-{index}",
        index * 3,
        0.25 * (index % 4 + 1),
        index % 2 == 0,
        index % 3 == 0,
        f"Max {index} & up" if index % 2 else None,
    )
    for index in range(ITEM_COUNT)
]
DATA = [
    {
        "id": index,
        "name": f"Item {index} & co",
        "owner": "Zoë" if index % 3 else "José",
        "status": "active" if index % 4 else "paused",
        "quantity": index * 7 % 50,
        "price": f"{index}.99",
        "updated": "2026-10-19",
        "tags": "<new>, sale",
    }
    for index in range(ITEM_COUNT)
]
# Keywords for htmlkit and hyphenated names for Jinja's xmlattr filter.
CACHED_ATTRIBUTES = [{f"data_row_{key}": value for key, value in row.items()} for row in DATA]
UNCACHED_ATTRIBUTES = [{f"data_new_{key}": value for key, value in row.items()} for row in DATA]
CACHED_DATA = [{f"data-row-{key}": value for key, value in row.items()} for row in DATA]
UNCACHED_DATA = [{f"data-new-{key}": value for key, value in row.items()} for row in DATA]
LINK = a(class_="nav-link", rel="noopener", target="_blank")

TEXT_TEMPLATE = ENVIRONMENT.from_string(
    "<div>{% for link in links %}<a>{{ link.text }}</a>{% endfor %}</div>"
)
LINK_TEMPLATE = ENVIRONMENT.from_string(
    '<div>{% for link in links %}<a class="nav-link" rel="noopener" target="_blank" '
    'href="{{ link.href }}" id="{{ link.id }}" title="{{ link.title }}">{{ link.text }}</a>'
    "{% endfor %}</div>"
)
FIELD_TEMPLATE = ENVIRONMENT.from_string(
    '<div>{% for field in fields %}<input type="number" name="{{ field.name }}" '
    'value="{{ field.value }}" step="{{ field.step }}" min="0"'
    "{% if field.required %} required{% endif %}{% if field.disabled %} disabled{% endif %}"
    '{% if field.placeholder is not none %} placeholder="{{ field.placeholder }}"{% endif %}>'
    "{% endfor %}</div>"
)
DATA_TEMPLATE = ENVIRONMENT.from_string(
    "<div>{% for attributes in rows %}<div{{ attributes|xmlattr }}></div>{% endfor %}</div>"
)


def render_text() -> str:
    """Render links with text and no attributes, as a baseline."""
    return str(div([a(link.text) for link in LINKS]))


def render_fresh() -> str:
    """Render links with six keyword attributes passed on every call."""
    return str(
        div(
            [
                a(
                    link.text,
                    class_="nav-link",
                    rel="noopener",
                    target="_blank",
                    href=link.href,
                    id=link.id,
                    title=link.title,
                )
                for link in LINKS
            ]
        )
    )


def render_merged() -> str:
    """Render links by adding three attributes to a prepared element with three."""
    return str(
        div([LINK(link.text, href=link.href, id=link.id, title=link.title) for link in LINKS])
    )


def render_mixed() -> str:
    """Render inputs with string, integer, float, boolean, and None attribute values."""
    return str(
        div(
            [
                input_(
                    type="number",
                    name=field.name,
                    value=field.value,
                    step=field.step,
                    min=0,
                    required=field.required,
                    disabled=field.disabled,
                    placeholder=field.placeholder,
                )
                for field in FIELDS
            ]
        )
    )


def render_cached() -> str:
    """Render divs whose data attributes are unpacked from dictionaries."""
    return str(div([div(**attributes) for attributes in CACHED_ATTRIBUTES]))


def render_uncached() -> str:
    """Render divs whose data attribute names were first used after the cache filled."""
    return str(div([div(**attributes) for attributes in UNCACHED_ATTRIBUTES]))


def _escape(value: object) -> str:
    """Escape a value by hand, independently of markupsafe."""
    return (
        str(value)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&#34;")
        .replace("'", "&#39;")
    )


def _expected_links(attributed: bool) -> str:
    """Assemble the expected links with or without their six attributes."""
    links = []
    for link in LINKS:
        attributes = (
            ' class="nav-link" rel="noopener" target="_blank" '
            f'href="{_escape(link.href)}" id="{link.id}" title="{_escape(link.title)}"'
            if attributed
            else ""
        )
        links.append(f"<a{attributes}>{_escape(link.text)}</a>")
    return "<div>" + "".join(links) + "</div>"


def _expected_fields() -> str:
    """Assemble the expected inputs, omitting false and None attributes."""
    inputs = []
    for field in FIELDS:
        html = (
            f'<input type="number" name="{field.name}" value="{field.value}" '
            f'step="{field.step}" min="0"'
        )
        if field.required:
            html += " required"
        if field.disabled:
            html += " disabled"
        if field.placeholder is not None:
            html += f' placeholder="{_escape(field.placeholder)}"'
        inputs.append(html + ">")
    return "<div>" + "".join(inputs) + "</div>"


def _expected_data(prefix: str) -> str:
    """Assemble the expected divs with data attributes named after the prefix."""
    divs = (
        "<div"
        + "".join(f' {prefix}{key}="{_escape(value)}"' for key, value in row.items())
        + "></div>"
        for row in DATA
    )
    return "<div>" + "".join(divs) + "</div>"


def _fill_cache() -> None:
    """Use enough new attribute names that htmlkit stops caching new ones."""
    for index in range(CACHE_FILL):
        div(**{f"data_fill_{index}": index})


def main() -> None:
    """Validate attribute output and report median rendering times per variant."""
    variants = (
        (
            "No attributes",
            0,
            render_text,
            lambda: TEXT_TEMPLATE.render(links=LINKS),
            _expected_links(False),
        ),
        (
            "Six attributes",
            6,
            render_fresh,
            lambda: LINK_TEMPLATE.render(links=LINKS),
            _expected_links(True),
        ),
        (
            "Six, three prepared",
            6,
            render_merged,
            lambda: LINK_TEMPLATE.render(links=LINKS),
            _expected_links(True),
        ),
        (
            "Mixed value types",
            8,
            render_mixed,
            lambda: FIELD_TEMPLATE.render(fields=FIELDS),
            _expected_fields(),
        ),
        (
            "Eight from dict",
            8,
            render_cached,
            lambda: DATA_TEMPLATE.render(rows=CACHED_DATA),
            _expected_data("data-row-"),
        ),
        (
            CACHE_FULL,
            8,
            render_uncached,
            lambda: DATA_TEMPLATE.render(rows=UNCACHED_DATA),
            _expected_data("data-new-"),
        ),
    )

    # Validation caches the attribute names of each variant. Filling the cache before
    # the last variant means its names, used for the first time afterwards, miss it.
    for name, _, render_htmlkit, render_jinja, expected in variants:
        if name == CACHE_FULL:
            _fill_cache()
        assert render_htmlkit() == render_jinja() == expected

    print(
        f"{REPEAT} repeats of {NUMBER:,} renders of {ITEM_COUNT} elements; median time per render"
    )
    print("Input preparation and Jinja compilation excluded; autoescaping enabled.")
    print(f"\n{'Variant':28}{'Attrs':>6}{'Output':>10}{'htmlkit':>14}{'Jinja':>14}")
    for name, count, render_htmlkit, render_jinja, expected in variants:
        timings = [
            median(repeat(render, number=NUMBER, repeat=REPEAT)) / NUMBER * 1_000_000
            for render in (render_htmlkit, render_jinja)
        ]
        print(
            f"{name:28}{count:6}{len(expected.encode()) / 1_000:8.1f} KB"
            + "".join(f"{timing:11.2f} µs" for timing in timings)
        )


if __name__ == "__main__":
    main()
