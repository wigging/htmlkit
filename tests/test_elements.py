"""Check element construction, attributes, void rules, reuse, and object semantics."""

import pickle
import re
from copy import copy, deepcopy
from types import MappingProxyType, SimpleNamespace

import pytest

from htmlkit import (
    Attribute,
    Child,
    Element,
    Fragment,
    Raw,
    bind,
    body,
    button,
    code,
    div,
    each,
    elements,
    li,
    link,
    meta,
    p,
    pre,
    span,
    textarea,
)


def test_element_exports() -> None:
    """Keep the same types and bindings available through both import paths."""
    assert elements.Attribute is Attribute
    assert elements.bind is bind
    assert elements.each is each


def test_public_construction() -> None:
    """Build elements directly with children and attributes."""
    element = Element("section", "<unsafe>&", p("<nested>"), title='"<&')
    expected = '<section title="&#34;&lt;&amp;">&lt;unsafe&gt;&amp;<p>&lt;nested&gt;</p></section>'
    assert str(element) == expected
    assert str(Element("p", "<unsafe>&")) == "<p>&lt;unsafe&gt;&amp;</p>"
    assert str(Element("p", (), "<unsafe>&")) == "<p>&lt;unsafe&gt;&amp;</p>"
    assert str(element("<next>", title=None)) == "<section>&lt;next&gt;</section>"
    assert str(Element("html", Element("my-widget"))) == (
        "<!doctype html><html><my-widget></my-widget></html>"
    )


@pytest.mark.parametrize("tag", ["", "P", "p onclick=x", "p><script", "p/", "p\n"])
def test_invalid_tag(tag):
    """Reject empty, uppercase, and unsafe tag names."""
    with pytest.raises(ValueError, match="Invalid HTML tag name"):
        Element(tag)


@pytest.mark.parametrize(
    "attributes, error",
    [({'x="injected"': "value"}, ValueError), ({"title": []}, TypeError)],
)
def test_constructor_attributes(attributes, error):
    """Reject invalid attribute names and unsupported values."""
    with pytest.raises(error):
        Element("p", "text", **attributes)


@pytest.mark.parametrize("tag", ["meta", "link", "img", "br"])
def test_constructor_void(tag: str) -> None:
    """Verify directly constructed void elements render and reject children."""
    element = Element(tag, id="example")
    assert str(element) == f'<{tag} id="example">'
    for child in ("text", "", None, []):
        with pytest.raises(ValueError, match="cannot have children"):
            Element(tag, child)


@pytest.mark.parametrize("element, tag", [(meta, "meta"), (link, "link")])
def test_void_elements(element, tag):
    """Verify void shortcuts support attribute updates but reject all children."""
    assert str(element) == f"<{tag}>"
    assert str(element()) == f"<{tag}>"
    base = element(id="original")
    assert str(base(id="updated", hidden=True, title=None)) == (f'<{tag} id="updated" hidden>')
    assert str(base) == f'<{tag} id="original">'
    assert str(base(id=None)) == f"<{tag}>"
    for child in ("text", "", None, [], (), 0):
        with pytest.raises(ValueError, match=f"The {tag} element cannot have children"):
            element(child)
    with pytest.raises(ValueError, match=f"The {tag} element cannot have children"):
        element(p("child"), id="example")


@pytest.mark.parametrize(
    "element, attrs, expected",
    [
        (p, {"self": "intro"}, '<p self="intro"></p>'),
        (p, {"content": "Hello"}, '<p content="Hello"></p>'),
        (meta, {"charset": "utf-8"}, '<meta charset="utf-8">'),
    ],
)
def test_keyword_attributes(element, attrs, expected):
    """Accept keyword attributes without reserving content-related names."""
    assert str(element(**attrs)) == expected


def test_attributes():
    """Verify normalized names and string, numeric, boolean, and null values."""
    assert (
        str(p(class_="intro", data_id=7, hidden=True, title=None, inert=False))
        == '<p class="intro" data-id="7" hidden></p>'
    )
    assert str(p(tabindex=0)) == '<p tabindex="0"></p>'
    assert str(Element("input", type_="number", min=-2.5, max=0.0, step=0.01)) == (
        '<input type="number" min="-2.5" max="0.0" step="0.01">'
    )
    assert str(p(for_="field", aria_label="Name")) == '<p for="field" aria-label="Name"></p>'
    assert str(p("Hello")) == "<p>Hello</p>"
    assert str(Element("p", "Hi", tag="custom", first="one", children="two")) == (
        '<p tag="custom" first="one" children="two">Hi</p>'
    )
    with pytest.raises(TypeError, match="Duplicate HTML attribute"):
        p(class_="one", **{"class": "two"})


@pytest.mark.parametrize(
    "name, normalized", [("ID", "id"), ("Class_", "class"), ("DATA_Key", "data-key")]
)
def test_attribute_case(name: str, normalized: str) -> None:
    """Normalize ASCII case for rendering, collisions, and inherited updates."""
    base = p("Original", **{name: "old", "title": "kept"})
    expected = f'<p {normalized}="old" title="kept">Original</p>'
    assert str(base) == expected
    with pytest.raises(TypeError, match="Duplicate HTML attribute"):
        p(**{name: "old", normalized: "new"})
    assert str(base("Changed", **{normalized: "new"})) == (
        f'<p {normalized}="new" title="kept">Changed</p>'
    )
    for omitted in (None, False):
        assert str(base(**{normalized: omitted})) == '<p title="kept"></p>'
    assert str(base) == expected


@pytest.mark.parametrize(
    "name, keyword",
    [
        ("className", "class_"),
        ("classname", "class_"),
        ("cls", "class_"),
        ("cls_", "class_"),
        ("CLS", "class_"),
        ("htmlFor", "for_"),
    ],
)
def test_misspelled_attributes(name: str, keyword: str) -> None:
    """Reject class and for spellings from other libraries, naming the keyword to use."""
    message = re.escape(f"Invalid HTML attribute name: '{name}'; use {keyword} instead")
    for _ in range(2):
        with pytest.raises(ValueError, match=message):
            p("text", **{name: "intro"})
    with pytest.raises(ValueError, match=message):
        p("text", id="main")(**{name: "intro"})
    assert str(p(class_name="a", html_for="b")) == '<p class-name="a" html-for="b"></p>'


@pytest.mark.parametrize(
    "child, hint",
    [
        (1.5, 'float; format it as text, such as f"{value:.2f}"'),
        (b"text", "bytes; decode it to text"),
        (bytearray(b"text"), "bytearray; decode it to text"),
        ((text for text in "ab"), "generator; collect it in a list or pass it to Fragment"),
        (map(str, [1, 2]), "map; collect it in a list or pass it to Fragment"),
        (object(), "object; use text, an integer, an element, a fragment, a list, or a tuple"),
    ],
)
def test_child_hints(child: object, hint: str) -> None:
    """Name the fix when a child is unsupported, however deeply it is nested."""
    message = re.escape(f"Unsupported HTML child: {hint}")
    for build in (p, lambda item: div([p("text"), (item,)]), lambda item: li.repeat([item])):
        with pytest.raises(TypeError, match=message):
            build(child)  # ty: ignore[invalid-argument-type]
    with pytest.raises(TypeError, match='keywords, such as class_="intro", not dictionaries'):
        p({"class": "intro"})  # ty: ignore[invalid-argument-type]


@pytest.mark.parametrize(
    "value, hint",
    [
        (["a", "b"], 'list; join the values into one string, such as " ".join(values)'),
        (("a", "b"), 'tuple; join the values into one string, such as " ".join(values)'),
        ({"a"}, 'set; join the values into one string, such as " ".join(values)'),
        ({"color": "red"}, "dict; use a string, a number, True, False, or None"),
    ],
)
def test_attribute_hints(value: object, hint: str) -> None:
    """Name the fix when an attribute value is unsupported, in a call or a template."""
    message = re.escape(f"Unsupported HTML attribute value: {hint}")
    with pytest.raises(TypeError, match=message):
        p(class_=value)  # ty: ignore[invalid-argument-type]
    with pytest.raises(TypeError, match=message):
        p(class_=each[0]).repeat([(value,)])


def test_child_syntax() -> None:
    """Render the same HTML from keywords, a chained call, and a subscript."""
    expected = '<p class="intro" id="main">Hello &amp; welcome</p>'
    assert str(p("Hello & welcome", class_="intro", id="main")) == expected
    assert str(p(class_="intro", id="main")("Hello & welcome")) == expected
    assert str(p(class_="intro", id="main")["Hello & welcome"]) == expected


def test_subscript() -> None:
    """Replace children through a subscript, keeping attributes and the original."""
    card = div("Old", class_="card")
    assert str(card[p("First"), "<&>", 2]) == '<div class="card"><p>First</p>&lt;&amp;&gt;2</div>'
    assert str(card[(p("First"), None), ("x", True)]) == '<div class="card"><p>First</p>x</div>'
    assert str(card[()]) == '<div class="card"></div>'
    assert str(card) == '<div class="card">Old</div>'
    assert str(div[div[div["deep"]]]) == "<div><div><div>deep</div></div></div>"
    assert str(pre["\ncode"]) == "<pre>\n\ncode</pre>"
    assert str(li(class_="item")[each.name].repeat([SimpleNamespace(name="<a>")])) == (
        '<li class="item">&lt;a&gt;</li>'
    )
    with pytest.raises(ValueError, match="The meta element cannot have children"):
        meta(charset="utf-8")["text"]
    with pytest.raises(TypeError, match="Unsupported HTML child: float"):
        p[1.5]  # ty: ignore[invalid-argument-type]


def test_not_iterable() -> None:
    """Reject iteration and membership tests instead of looping over subscripts."""
    with pytest.raises(TypeError, match="not iterable"):
        iter(p("text"))
    with pytest.raises(TypeError):
        "text" in p("text")  # noqa: B015  # ty: ignore[unsupported-operator]


def test_generated_attribute_names():
    """Render many distinct runtime attribute names, beyond any internal name cache."""
    names = {f"data_key_{index}": index for index in range(1500)}
    rendered = str(p(**names))
    assert rendered.startswith('<p data-key-0="0" data-key-1="1"')
    assert rendered.count("=") == 1500 and rendered.endswith('data-key-1499="1499"></p>')
    assert str(p(data_key_1499="again")) == '<p data-key-1499="again"></p>'
    with pytest.raises(ValueError, match="Invalid HTML attribute name"):
        p(**{"data_key_1500 onclick": "x"})


def test_special_attribute_names() -> None:
    """Accept a leading at sign and keep a lone underscore as written."""
    assert str(button("Go", **{"@click.shift": "go()"})) == (
        '<button @click.shift="go()">Go</button>'
    )
    toggle = div(_="on click toggle .open")
    assert str(toggle) == '<div _="on click toggle .open"></div>'
    assert str(toggle("Menu", _=None)) == "<div>Menu</div>"
    for name in ("a@b", "__", "@click onclick"):
        with pytest.raises(ValueError, match="Invalid HTML attribute name"):
            p(**{name: "x"})


def test_boolean_children() -> None:
    """Render nothing for boolean children in every position."""
    error = ""
    assert str(p(False)) == str(p(True)) == "<p></p>"
    assert str(p("a", False, [True, "b"], error and span(error))) == "<p>ab</p>"
    assert str(div(True and span("shown"), class_="note")) == (
        '<div class="note"><span>shown</span></div>'
    )
    assert str(Fragment(False, 0, True, 1)) == "01"
    assert str(li.repeat([False, "x"])) == "<li></li><li>x</li>"
    assert str(li(each).repeat([True, 0])) == "<li></li><li>0</li>"
    with pytest.raises(ValueError, match="cannot have children"):
        meta(False)


def test_positional_attributes() -> None:
    """Reject positional attribute mappings in every position."""
    with pytest.raises(TypeError):
        p("Hello", {"class": "intro"})  # ty: ignore[invalid-argument-type]
    with pytest.raises(TypeError):
        p({"id": "first"})  # ty: ignore[invalid-argument-type]
    with pytest.raises(TypeError):
        Element("p", MappingProxyType({"id": "first"}))  # ty: ignore[invalid-argument-type]


def test_reuse():
    """Verify element calls replace children and merge attributes without mutation."""
    base = p("Original", class_="note")
    changed = base("Changed", class_="new", id="message")
    assert str(base) == '<p class="note">Original</p>'
    assert str(changed) == '<p class="new" id="message">Changed</p>'
    assert str(changed("Kept", class_=None)) == '<p id="message">Kept</p>'
    assert str(changed) == '<p class="new" id="message">Changed</p>'
    assert str(base("Original", class_=None)) == "<p>Original</p>"
    assert str(base("Next & <last>")) == '<p class="note">Next &amp; &lt;last&gt;</p>'
    assert str(base()) == '<p class="note"></p>'
    assert str(p) == "<p></p>"


def test_empty_call() -> None:
    """Drop children with an empty call, leaving elements without children unchanged."""
    assert str(p()) == "<p></p>"
    assert str(p()("Hi")) == "<p>Hi</p>"
    assert str(p("Hi")()) == "<p></p>"
    assert str(div(div(p("Hi")))()) == "<div></div>"
    assert str(meta(charset="utf-8")()) == '<meta charset="utf-8">'
    assert str(pre(class_="code")()("\nHi")) == '<pre class="code">\n\nHi</pre>'
    bound = span(title=each.name)().repeat([SimpleNamespace(name="A")])
    assert str(bound) == '<span title="A"></span>'


def test_legacy_pickle() -> None:
    """Restore and update elements pickled before tag definitions gained a fifth entry."""
    # Pickled by htmlkit 26.12: p("Hi", class_="note"), meta(charset="utf-8"), pre("\nHi").
    payload = (
        b"\x80\x04\x95\x10\x01\x00\x00\x00\x00\x00\x00\x8c\x10htmlkit.elements\x94\x8c\x08"
        b"_element\x94\x93\x94h\x00\x8c\x07Element\x94\x93\x94(\x8c\x01p\x94}\x94\x8c\x05class"
        b'\x94\x8c\x04note\x94s\x8c\x0f<p class="note"\x94\x8c\x04</p>\x94t\x94\x8c\x16'
        b'<p class="note">Hi</p>\x94\x87\x94R\x94h\x02h\x04(\x8c\x04meta\x94}\x94\x8c\x07charset'
        b'\x94\x8c\x05utf-8\x94s\x8c\x15<meta charset="utf-8"\x94\x8c\x00\x94t\x94\x8c\x16'
        b'<meta charset="utf-8">\x94\x87\x94R\x94h\x02h\x04(\x8c\x03pre\x94}\x94\x8c\x04<pre\x94'
        b"\x8c\x06</pre>\x94t\x94\x8c\x0f<pre>\n\nHi</pre>\x94\x87\x94R\x94\x87\x94."
    )
    note, charset, code_block = pickle.loads(payload)
    assert (note, charset, code_block) == (
        p("Hi", class_="note"),
        meta(charset="utf-8"),
        pre("\nHi"),
    )
    assert str(note("A & B")) == '<p class="note">A &amp; B</p>'
    assert str(note(span("A"), 2, id="a")) == '<p class="note" id="a"><span>A</span>2</p>'
    assert str(charset(id="a")) == '<meta charset="utf-8" id="a">'
    assert str(code_block("\nNext")) == "<pre>\n\nNext</pre>"
    assert pickle.loads(pickle.dumps(note))("Hi") == note


@pytest.mark.parametrize(
    "element, expected, updated",
    [
        (
            p("A & <B>", class_="note"),
            '<p class="note">A &amp; &lt;B&gt;</p>',
            '<p class="note" id="updated"></p>',
        ),
        (
            meta(charset="utf-8"),
            '<meta charset="utf-8">',
            '<meta charset="utf-8" id="updated">',
        ),
    ],
)
def test_element_copy(element, expected, updated):
    """Verify shallow and deep copying preserve rendering and attribute updates."""
    for cloned in (copy(element), deepcopy(element)):
        assert isinstance(cloned, Element)
        assert str(cloned) == expected
        assert str(cloned(id="updated")) == updated
        assert str(cloned) == str(element) == expected


def test_child_snapshot():
    """Verify later changes to child lists do not alter rendered elements."""
    children: list[Child] = [p("First"), (None, " & ", 0)]
    element = body(children)
    children.clear()
    assert str(element) == "<body><p>First</p> &amp; 0</body>"


def test_equality():
    """Verify equality and hashing distinguish markup types and rendered content."""
    assert p("A", id="x") == p("A", id="x") == Element("p", "A", id="x")
    assert p("A") != p("B") and p("A") != Element("div", "A")
    assert Fragment(p("A")) == Fragment(p("A")) != p("A")
    assert Raw("<p>A</p>") != p("A")
    assert p("A") != "<p>A</p>"
    assert len({p("A"), p("A"), Fragment(p("A")), Raw("<p>A</p>")}) == 3
    assert repr(p("A & B")) == "Element('<p>A &amp; B</p>')"


def test_leading_newline():
    """Double a leading newline in pre and textarea, which HTML parsers drop."""
    assert str(textarea("\nx", name="b")) == '<textarea name="b">\n\nx</textarea>'
    assert str(pre(["\na", "b"])) == "<pre>\n\nab</pre>"
    assert str(pre(Fragment("\nf"), span("s"))) == "<pre>\n\nf<span>s</span></pre>"
    assert str(textarea("x")) == "<textarea>x</textarea>"
    assert str(textarea()) == str(textarea("")) == "<textarea></textarea>"
    assert str(div("\nx")) == "<div>\nx</div>"
    assert str(pre(code("\nc"))) == "<pre><code>\nc</code></pre>"
    assert str(textarea.repeat(["\none", "two"])) == (
        "<textarea>\n\none</textarea><textarea>two</textarea>"
    )
    # A placeholder may fill in a newline, so a template always guards its content.
    field = textarea(each.bio, name=each.name)
    rows = [SimpleNamespace(bio="\nlead", name="a"), SimpleNamespace(bio="plain", name="b")]
    assert str(field.repeat(rows)) == (
        '<textarea name="a">\n\nlead</textarea><textarea name="b">\nplain</textarea>'
    )


def test_leading_carriage_return():
    """Guard a leading carriage return, which HTML parsers read as a newline."""
    assert str(pre("\rx")) == "<pre>\n\rx</pre>"
    assert str(pre("\r\nx")) == "<pre>\n\r\nx</pre>"
    assert str(textarea("\r\nx", name="b")) == '<textarea name="b">\n\r\nx</textarea>'
    assert str(pre(["\ra", "b"])) == "<pre>\n\rab</pre>"
    assert str(pre(Fragment("\r\nf"), span("s"))) == "<pre>\n\r\nf<span>s</span></pre>"
    assert str(pre("x\r")) == "<pre>x\r</pre>"
    assert str(div("\rx")) == "<div>\rx</div>"
    assert str(textarea.repeat(["\r\none", "two"])) == (
        "<textarea>\n\r\none</textarea><textarea>two</textarea>"
    )
    field = textarea(each.bio, name=each.name)
    rows = [SimpleNamespace(bio="\r\nlead", name="a")]
    assert str(field.repeat(rows)) == '<textarea name="a">\n\r\nlead</textarea>'
    # Static content after a bound attribute is guarded as well.
    assert str(pre("\rx", id=each.name).repeat(rows)) == '<pre id="a">\n\rx</pre>'
