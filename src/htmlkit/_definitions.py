"""Validate HTML names and cache tag definitions and normalized attribute names."""

import re
from collections.abc import Mapping
from functools import lru_cache

type Attribute = str | int | float | bool | None

_ATTRIBUTE_NAME = re.compile(r"[A-Za-z_:@][A-Za-z0-9_.:-]*")
_TAG_NAME = re.compile(r"[a-z][a-z0-9-]*")
_VOID_TAGS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)
# HTML parsers drop one newline right after these opening tags. They read a carriage
# return as a newline too, whether or not a line feed follows it.
NEWLINE_TAGS = frozenset({"listing", "pre", "textarea"})

# Keyword argument names are almost always literals, so map each one seen to its
# normalized, validated attribute name. A dict lookup beats an lru_cache call, and the
# size cap bounds memory when names are generated at runtime.
ATTRIBUTE_NAMES: dict[str, str] = {}
_ATTRIBUTE_NAME_LIMIT = 1024

# Other libraries spell the class and for attributes these ways. None is an HTML
# attribute, and rendering one as written would silently lose the styling or the label,
# so each is rejected with the keyword to use instead.
_MISSPELLED_NAMES = {"classname": "class_", "cls": "class_", "htmlfor": "for_"}


def attribute_name(keyword: str) -> str:
    """Normalize a keyword into an attribute name, validating and caching it."""
    # A lone underscore is the hyperscript attribute, so it is kept as written.
    name = keyword if keyword == "_" else keyword.removesuffix("_").replace("_", "-")
    if not _ATTRIBUTE_NAME.fullmatch(name):
        raise ValueError(f"Invalid HTML attribute name: {name!r}")
    name = name.lower()
    if name in _MISSPELLED_NAMES:
        raise ValueError(
            f"Invalid HTML attribute name: {keyword!r}; use {_MISSPELLED_NAMES[name]} instead"
        )
    if len(ATTRIBUTE_NAMES) < _ATTRIBUTE_NAME_LIMIT:
        ATTRIBUTE_NAMES[keyword] = name
    return name


def check_duplicates(attributes: Mapping[str, Attribute]) -> None:
    """Raise for the first pair of keywords that normalize to the same attribute name."""
    seen: set[str] = set()
    for keyword in attributes:
        name = attribute_name(keyword)
        if name in seen:
            raise TypeError(f"Duplicate HTML attribute: {name!r}")
        seen.add(name)


# A tag definition is the tuple ``(name, attributes, opening, closing, plain)``: the
# validated tag name, its normalized attributes, the opening tag without its final ``>``
# so that rendering can append the content in one string build, the closing tag, which
# is empty for void elements, and whether children can be wrapped as they are. That flag
# is false for void elements, for tags that drop a leading newline, and for an opening
# tag holding placeholders, so one test keeps all three off the common paths. A plain
# tuple builds and unpacks faster than any class, and the attributes dict is shared
# between elements and never mutated after creation.
type Tag = tuple[str, dict[str, Attribute], str, str, bool]


def opening_tag(tag: str) -> str:
    """Return the start of an opening tag, prefixing the document element's doctype."""
    return "<!doctype html><html" if tag == "html" else f"<{tag}"


@lru_cache(maxsize=256)
def tag_definition(tag: str) -> Tag:
    """Validate a tag name and build its attribute-free definition."""
    if not _TAG_NAME.fullmatch(tag):
        raise ValueError(f"Invalid HTML tag name: {tag!r}")
    closing = "" if tag in _VOID_TAGS else f"</{tag}>"
    return tag, {}, opening_tag(tag), closing, bool(closing) and tag not in NEWLINE_TAGS
