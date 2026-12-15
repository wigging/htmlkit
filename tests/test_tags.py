"""Check HTML tag exports, names, and rendering behavior."""

import builtins
import keyword

import pytest

import htmlkit
from htmlkit import Element, tags

VOID = {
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
    "source",
    "track",
    "wbr",
}


@pytest.mark.parametrize("name", tags.__all__)
def test_tag_renders_its_html_name(name):
    """Verify each exported tag renders its HTML name and accepts attributes."""
    element = getattr(tags, name)
    tag = name.rstrip("_")
    assert isinstance(element, Element)
    assert getattr(htmlkit, name) is element
    prefix = "<!doctype html>" if tag == "html" else ""
    closing = "" if tag in VOID else f"</{tag}>"
    assert str(element(id="x")) == f'{prefix}<{tag} id="x">{closing}'
    if tag in VOID:
        with pytest.raises(ValueError, match="cannot have children"):
            element("text")
    else:
        assert str(element("<")) == f"{prefix}<{tag}>&lt;{closing}"


def test_tag_module_covers_the_living_standard():
    """Verify tag coverage, unique exports, and Python-safe names."""
    assert len(tags.__all__) == len(set(tags.__all__)) == 113
    assert not any(keyword.iskeyword(name) for name in tags.__all__)
    assert not set(tags.__all__) & set(dir(builtins))
    assert set(tags.__all__) <= set(htmlkit.__all__)
    assert "svg" not in tags.__all__ and "math" not in tags.__all__
    for name in ("input", "map", "object", "del"):
        assert not hasattr(htmlkit, name) and not hasattr(tags, name)
