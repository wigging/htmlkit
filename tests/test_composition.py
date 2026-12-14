"""Check fragment construction, nesting, snapshots, and repeated elements."""

import gc
from copy import copy, deepcopy
from operator import itemgetter
from types import SimpleNamespace
from typing import NamedTuple
from weakref import ref

import pytest

from htmlkit import (
    Child,
    Element,
    Fragment,
    Raw,
    a,
    article,
    bind,
    body,
    br,
    div,
    each,
    input_,
    li,
    link,
    meta,
    p,
    pre,
    section,
    span,
    td,
    tr,
    ul,
)


def test_fragment() -> None:
    """Escape and nest children without a wrapping tag."""
    fragment = Fragment("<unsafe> & ", p("雪"), (None, 0, ["café"]))
    expected = "&lt;unsafe&gt; &amp; <p>雪</p>0café"
    assert str(fragment) == expected
    assert str(Fragment()) == str(Fragment.from_iterable([])) == ""
    assert str(body(Fragment(fragment, "!"))) == f"<body>{expected}!</body>"
    assert str(Fragment(str(p("<&")))) == "&lt;p&gt;&amp;lt;&amp;amp;&lt;/p&gt;"


def test_fragment_snapshot() -> None:
    """Consume iterable children immediately and retain their rendered content."""
    children: list[Child] = ["<unsafe> & ", p("雪"), (None, 0, ["café"])]
    generated = (child for child in children)
    fragment = Fragment.from_iterable(generated)
    assert list(generated) == []
    children.clear()
    assert str(fragment) == "&lt;unsafe&gt; &amp; <p>雪</p>0café"


def test_child_rendering() -> None:
    """Render mixed children the same way in calls, fragments, and both repeat forms."""

    class _Label(str):
        def __html__(self) -> str:
            return "<b>label</b>"

    children: list[Child] = ["<&", None, True, 0, (False, [Raw("<br>"), _Label("text")]), p("x")]
    content = "&lt;&amp;0<br><b>label</b><p>x</p>"
    assert str(Fragment.from_iterable(iter(children))) == str(Fragment(*children)) == content
    expected = f"<div>{content}</div>"
    assert str(div(*children)) == str(div(children)) == expected
    assert str(div.repeat([children])) == str(div(each).repeat([children])) == expected


def test_group_bindings() -> None:
    """Keep child slots aligned across tags, fragments, and repeated groups."""
    children = (each[0], [" & ", span(each[1])])
    rows = [("\n<first>", "A&B")]
    expected = "<pre>\n\n&lt;first&gt; &amp; <span>A&amp;B</span></pre>"
    for group in (
        pre(*children),
        pre(children),
        pre(Fragment.from_iterable(iter(children))),
        pre.repeat([children]),
        pre(each).repeat([children]),
    ):
        assert str(div(group).repeat(rows)) == f"<div>{expected}</div>"


def test_typed_lists() -> None:
    """Accept lists of individual child types without widening them to list[Child]."""
    rows = [li("First"), li("Second")]
    labels: list[str] = ["A", " & B"]
    groups: list[list[Element]] = [rows]
    content: Child = groups

    assert str(ul(rows)) == "<ul><li>First</li><li>Second</li></ul>"
    assert ul[content] == Element("ul", rows)
    assert str(p("Labels: ", labels)) == "<p>Labels: A &amp; B</p>"
    assert Fragment(labels, groups) == Fragment.from_iterable([labels, rows])


def test_invalid_lists() -> None:
    """Reject unsupported list items and other sequences in both ty and Python."""
    prices = [1.5, 2.5]
    with pytest.raises(TypeError, match="float"):
        div(prices)  # ty: ignore[invalid-argument-type]
    with pytest.raises(TypeError, match="float"):
        div([[[prices]]])  # ty: ignore[invalid-argument-type]
    with pytest.raises(TypeError, match="bytes"):
        Fragment(b"text")  # ty: ignore[invalid-argument-type]
    with pytest.raises(TypeError, match="range"):
        p(range(3))  # ty: ignore[invalid-argument-type]


def test_fragment_copy() -> None:
    """Copy fragments without escaping their content again."""
    fragment = Fragment("<&", p("nested"))
    for cloned in (copy(fragment), deepcopy(fragment)):
        assert isinstance(cloned, Fragment)
        assert str(body(cloned)) == "<body>&lt;&amp;<p>nested</p></body>"


@pytest.mark.parametrize("child", [{"id": "not-attributes"}, object()])
def test_fragment_rejects_invalid_children(child):
    """Reject mappings and unsupported objects as fragment children."""
    with pytest.raises(TypeError):
        Fragment(child)
    with pytest.raises(TypeError):
        Fragment.from_iterable([child])


@pytest.mark.parametrize("container", [p, Fragment])
def test_generator_children_rejected(container):
    """Require explicit iterable APIs rather than accepting generators as children."""
    children = (text for text in ["<one>", " & two"])
    with pytest.raises(TypeError, match="Unsupported HTML child"):
        container(children)
    assert str(Fragment.from_iterable(children)) == "&lt;one&gt; &amp; two"


def test_repeat():
    """Verify repeated elements snapshot content and retain the base attributes."""
    row = li("replaced", class_='a&"b')
    nested: list[Child] = ["雪 & ", p("<inside>")]
    items: list[Child] = ["<one> \"' &", 0, None, nested]
    fragment = row.repeat(item for item in items)
    assert isinstance(fragment, Fragment)
    items.clear()
    nested.clear()
    expected = (
        '<li class="a&amp;&#34;b">&lt;one&gt; &#34;&#39; &amp;</li>'
        '<li class="a&amp;&#34;b">0</li>'
        '<li class="a&amp;&#34;b"></li>'
        '<li class="a&amp;&#34;b">雪 &amp; <p>&lt;inside&gt;</p></li>'
    )
    assert str(fragment) == expected
    assert str(ul(fragment)) == f"<ul>{expected}</ul>"
    assert str(body("Before ", [fragment, (fragment,)], " after")) == (
        f"<body>Before {expected}{expected} after</body>"
    )
    assert str(p.repeat([fragment])) == f"<p>{expected}</p>"
    assert str(row) == '<li class="a&amp;&#34;b">replaced</li>'
    assert str(ul(li.repeat([]))) == "<ul></ul>"
    assert str(ul(str(li.repeat(["<unsafe>"])))) == (
        "<ul>&lt;li&gt;&amp;lt;unsafe&amp;gt;&lt;/li&gt;</ul>"
    )


def test_nested_wrappers():
    """Verify single-element wrapping renders mixed tags, runs, branches, and copies."""
    inner = div(div(p("a & <b>")))
    expected = "<div><div><p>a &amp; &lt;b&gt;</p></div></div>"
    boxed = div(class_="box")
    chain = article(section(boxed(boxed(inner))))
    assert str(chain) == (
        f'<article><section><div class="box"><div class="box">{expected}</div></div>'
        "</section></article>"
    )
    assert str(inner) == expected
    # Wrapping the same child twice must not alter the child or the sibling branch.
    first, second = div(inner), span(inner)
    assert str(first) == f"<div>{expected}</div>"
    assert str(second) == f"<span>{expected}</span>"
    assert str(inner) == expected
    assert str(body(chain, " & ", second)) == f"<body>{chain} &amp; {second}</body>"
    assert str(div(inner, id="x")) == f'<div id="x">{expected}</div>'
    assert str(div(br)) == "<div><br></div>"
    assert str(inner("replaced")) == "<div>replaced</div>"
    flat = div(div(p("a & <b>")), None)
    assert inner == flat and hash(inner) == hash(flat)
    assert repr(inner) == f"Element({expected!r})"
    for cloned in (copy(chain), deepcopy(chain)):
        assert str(cloned) == str(chain)
    with pytest.raises(AttributeError, match="no attribute 'missing'"):
        inner.missing  # noqa: B018


@pytest.mark.parametrize("items", [[{"id": "not-an-attribute-update"}], [object()]])
def test_repeat_rejects_invalid_content(items):
    """Reject mappings and unsupported objects as repeated content."""
    with pytest.raises(TypeError):
        li.repeat(items)


@pytest.mark.parametrize("element", [meta, link])
@pytest.mark.parametrize("items", [[], [None], ["text"]])
def test_repeat_rejects_void_elements(element: Element, items: list[Child]) -> None:
    """Reject repeating void elements even with an empty iterable."""
    with pytest.raises(ValueError, match="cannot have children"):
        element.repeat(items)


class Item(NamedTuple):
    """A record for template tests."""

    id: int
    name: str
    href: str
    active: bool
    note: str | None


ITEMS = [
    Item(1, "A & <b>", "/a?x=1&y=2", True, None),
    Item(2, "雪", "/b", False, 'say "hi"'),
]


def test_repeat_template() -> None:
    """Fill bound children and attributes from each item in one call."""
    row = tr(
        td(each.id, class_="row " + each.name),
        td(a(each.name, href=each.href), hidden=each(lambda item: not item.active)),
        td(each(lambda item: item.id * 2), " {literal}", title=each.note),
        id=each(lambda item: f"row-{item.id}"),
    )
    fragment = row.repeat(iter(ITEMS))
    assert isinstance(fragment, Fragment)
    assert str(fragment) == (
        '<tr id="row-1"><td class="row A &amp; &lt;b&gt;">1</td>'
        '<td><a href="/a?x=1&amp;y=2">A &amp; &lt;b&gt;</a></td>'
        "<td>2 {literal}</td></tr>"
        '<tr id="row-2"><td class="row 雪">2</td>'
        '<td hidden><a href="/b">雪</a></td>'
        '<td title="say &#34;hi&#34;">4 {literal}</td></tr>'
    )
    assert str(row.repeat([])) == ""
    # Templates compose: a bound value may itself be a repeated fragment or an element.
    groups = [("Fruit", ["Apple", "Pear & fig"]), ("Empty", [])]
    nested = li(each[0], ul(each(lambda group: li.repeat(group[1]))))
    assert str(ul(nested.repeat(groups))) == (
        "<ul><li>Fruit<ul><li>Apple</li><li>Pear &amp; fig</li></ul></li>"
        "<li>Empty<ul></ul></li></ul>"
    )
    assert str(p(each).repeat(["<x>", 0, None, span("y"), Raw("<i>")])) == (
        "<p>&lt;x&gt;</p><p>0</p><p></p><p><span>y</span></p><p><i></p>"
    )
    assert str(p(bind()).repeat(["<x>"])) == "<p>&lt;x&gt;</p>"


def test_repeat_integers() -> None:
    """Render integers without bypassing escaping or HTML hooks on subclasses."""

    class _TextInt(int):
        def __str__(self) -> str:
            return "<one & two>"

    class _HtmlInt(int):
        def __html__(self) -> str:
            return "<b>three</b>"

    assert str(p(each).repeat([0, -12, 10**30, True, False, _TextInt(1), _HtmlInt(3)])) == (
        "<p>0</p><p>-12</p><p>1000000000000000000000000000000</p>"
        "<p></p><p></p><p>&lt;one &amp; two&gt;</p><p><b>three</b></p>"
    )


def test_repeat_reentrant() -> None:
    """Keep outer row content intact when a binding fills the same template."""
    row = p(
        each[0],
        title=each(lambda item: str(row.repeat([("inner", False)])) if item[1] else None),
    )
    assert str(row.repeat([("outer &", True), ("last", False)])) == (
        '<p title="&lt;p&gt;inner&lt;/p&gt;">outer &amp;</p><p>last</p>'
    )
    assert str(row.repeat([("again", False)])) == "<p>again</p>"


def test_repeat_stateful_values() -> None:
    """Preserve stateful getters and conversions, even for repeated placeholders."""
    count = 0

    class _Child:
        def __html__(self) -> str:
            nonlocal count
            count += 1
            return f"<b>{count}</b>"

    class _Attribute(int):
        def __str__(self) -> str:
            nonlocal count
            count += 1
            return f"&{count}"

    def child(item: object) -> _Child:
        nonlocal count
        count += 1
        return _Child()

    def attribute(item: object) -> _Attribute:
        nonlocal count
        count += 1
        return _Attribute(count)

    content = each(child)
    value = each(attribute)
    row = p(content, content, title=value, data_note="step " + value)
    assert str(row.repeat([None, None])) == (
        '<p title="&amp;6" data-note="step &amp;8"><b>3</b><b>4</b></p>'
        '<p title="&amp;14" data-note="step &amp;16"><b>11</b><b>12</b></p>'
    )


def test_repeat_value_lifetime() -> None:
    """Release converted attribute values before evaluating the next binding."""

    class _Value(str):
        pass

    references: list[ref[_Value]] = []

    def value(item: object) -> _Value:
        gc.collect()
        result = _Value("retained" if any(reference() for reference in references) else "released")
        references.append(ref(result))
        return result

    row = p(title=each(value), data_note="x" + each(value))
    assert str(row.repeat([None, None])) == (
        '<p title="released" data-note="xreleased"></p>'
        '<p title="released" data-note="xreleased"></p>'
    )


def test_lost_bindings() -> None:
    """Render formatted markers as text once their accessor references are discarded."""
    for text in (
        f"Hello {each[0]}",
        "".join(["Hello ", each[0]]),
        "Hello {}".format(each[0]),  # noqa: UP032 - exercise str.format, not an f-string
    ):
        assert str(p(text, each[1]).repeat([("Alice", "Bob")])) == f"<p>{text}Bob</p>"
        field = input_(value=text, name=each[1])
        assert str(field.repeat([("Alice", "Bob")])) == f'<input value="{text}" name="Bob">'
    assert str(p(title="a\x00b").repeat(["next"])) == '<p title="a\x00b">next</p>'


def test_forged_markers() -> None:
    """Keep text that looks like a placeholder marker as text."""
    secret, name = each.secret, each.name
    forged = f"hi {secret}{name}\x00999\x00"
    items = [SimpleNamespace(name="ann", secret="S1")]
    row = li(span(name), p(forged), Raw(forged), a("x", href=forged), title=secret)
    assert str(row.repeat(items)) == (
        f'<li title="S1"><span>ann</span><p>{forged}</p>{forged}<a href="{forged}">x</a></li>'
    )
    assert str(li(title=forged).repeat(["a"])) == f'<li title="{forged}">a</li>'
    # A filled value that looks like a marker stays text in a later template.
    filled = li(name).repeat([SimpleNamespace(name=f"x{secret}")])
    assert str(div(filled, title=secret).repeat(items)) == (
        f'<div title="S1"><li>x{secret}</li></div>'
    )


@pytest.mark.parametrize("render", [False, True])
def test_binding_lifetime(render: bool) -> None:
    """Keep callbacks alive with copied templates, but not with rendered results."""

    class _Context:
        def label(self, item: str) -> str:
            return f"{item} & label"

    context = _Context()
    reference = ref(context)
    placeholder = deepcopy(copy(bind(context.label)))
    del context
    row = p(Fragment.from_iterable(span(placeholder) for _ in range(2)), title="for " + placeholder)
    cloned = deepcopy(copy(row))
    del placeholder, row
    gc.collect()
    assert reference() is not None
    if render:
        result = cloned.repeat(["one", "two"])
        assert str(result) == (
            '<p title="for one &amp; label"><span>one &amp; label</span>'
            '<span>one &amp; label</span></p><p title="for two &amp; label">'
            "<span>two &amp; label</span><span>two &amp; label</span></p>"
        )
    del cloned
    gc.collect()
    assert reference() is None


def test_discarded_binding() -> None:
    """Release callbacks even when a placeholder is never used in a template."""

    def label(item: object) -> object:
        return item

    reference = ref(label)
    placeholder = each(label)
    del label
    gc.collect()
    assert reference() is not None
    del placeholder
    gc.collect()
    assert reference() is None


def test_repeat_template_attributes() -> None:
    """Drop, flag, or quote whole bound attributes, including on void and prepared elements."""
    field = input_(name=each.name, disabled=each.active, value=each.id)
    assert str(field.repeat(ITEMS)) == (
        '<input name="A &amp; &lt;b&gt;" disabled value="1"><input name="雪" value="2">'
    )
    assert str(td(each.id, title=each.note).repeat(ITEMS)) == (
        '<td>1</td><td title="say &#34;hi&#34;">2</td>'
    )
    link = a(href=each.href, class_="nav")
    for added in (link(each.name, title=each.note), link(each.name, class_="nav", title=each.note)):
        assert str(added.repeat(ITEMS)) == (
            '<a href="/a?x=1&amp;y=2" class="nav">A &amp; &lt;b&gt;</a>'
            '<a href="/b" class="nav" title="say &#34;hi&#34;">雪</a>'
        )
    row = p(title=bind(), data_note="x" + bind())
    assert str(row.repeat([None, False, True, 0, "", -1.5])) == (
        '<p data-note="x"></p><p data-note="xFalse"></p>'
        '<p title data-note="xTrue"></p><p title="0" data-note="x0"></p>'
        '<p title="" data-note="x"></p><p title="-1.5" data-note="x-1.5"></p>'
    )
    staged = div(row.repeat([each.name]))
    assert str(staged.repeat([SimpleNamespace(name="A & 雪")])) == (
        '<div><p title="A &amp; 雪" data-note="xA &amp; 雪"></p></div>'
    )
    with pytest.raises(TypeError, match="Unsupported HTML attribute value"):
        td(title=each(lambda item: [item])).repeat(ITEMS)


def test_repeat_converted_binding() -> None:
    """Keep converted placeholders in whole attributes and interpolated text."""

    class _Deferred(int):
        def __str__(self) -> str:
            return bind()

    row = p(hidden=bind(), title="prefix " + bind())
    staged = div(row.repeat([_Deferred(1), "plain"]))
    direct = div(
        p(hidden=_Deferred(1), title="prefix " + bind()),
        p(hidden="plain", title="prefix plain"),
    )
    escaped = "A &amp; &lt;B&gt; &#34;雪&#34;"
    plain = '<p hidden="plain" title="prefix plain"></p>'
    for template in (direct, staged):
        assert str(template.repeat([True, 'A & <B> "雪"'])) == (
            f'<div><p hidden title="prefix True"></p>{plain}</div>'
            f'<div><p hidden="{escaped}" title="prefix {escaped}"></p>{plain}</div>'
        )


def test_each_and_bind() -> None:
    """Share placeholders per accessor and reject accessors that cannot read an item."""
    assert each.name == bind("name") == each("name") and each.name != each.id
    assert each[0] != each["0"] != each("0")
    assert repr(each) == "each"
    assert str(td(each("owner.name")).repeat([SimpleNamespace(owner=ITEMS[1])])) == "<td>雪</td>"
    assert str(td(each[1], each["count"]).repeat([{1: "a&", "count": 3}])) == "<td>a&amp;3</td>"
    assert str(td(each[0], bind(itemgetter(1))).repeat([("x", "y")])) == "<td>xy</td>"
    with pytest.raises(TypeError, match="Unsupported binding accessor"):
        bind(1.5)  # ty: ignore[invalid-argument-type]
    with pytest.raises(AttributeError):
        td(each.missing).repeat(ITEMS)
    with pytest.raises(AttributeError):
        each.__missing__  # noqa: B018
    # A placeholder is only filled by repeat(); other renders keep it as a marker.
    assert "\x00" in str(td(bind("id")))
