"""Create HTML elements, fragments, and documents using Python objects.

Children are positional arguments and attributes are keywords. Text and attribute
values are escaped, and elements are immutable.

>>> from htmlkit import Element, Fragment, Raw, a, div, each, html, li, p, ul
>>> str(p("A < B ", a("Docs", href="/docs"), class_="note", data_id=7))
'<p class="note" data-id="7">A &lt; B <a href="/docs">Docs</a></p>'

Attributes: one trailing underscore is dropped and the other underscores become
hyphens, so write ``class_``, ``for_``, ``aria_label``, and ``hx_get``. Unpack a
dictionary for any other name, such as ``**{"@click": "save()"}``. Values are
strings or numbers; ``True`` renders the bare name, and ``False`` and ``None``
omit the attribute.

Children: text, integers, elements, fragments, and lists or tuples of these.
``None``, ``True``, and ``False`` render nothing, so ``error and p(error)`` adds
a child only when there is an error. Format a float as text, and pass a list
rather than a generator. ``repeat()`` builds one element per item, filling
``each`` placeholders from it.

>>> str(ul([li(name) for name in ["Ann", "Bo"]]))
'<ul><li>Ann</li><li>Bo</li></ul>'
>>> str(ul(li(each["name"], id=each["id"]).repeat([{"name": "Ann", "id": "a1"}])))
'<ul><li id="a1">Ann</li></ul>'

Calling an element returns a new one with the attributes merged and the children
replaced, so attributes can also come first, as in ``div(class_="card")(p("Hi"))``
or ``div(class_="card")[p("Hi")]``. ``Fragment`` groups children without a tag,
and ``Raw`` inserts trusted HTML without escaping it. Pass elements as children
directly; converting one with ``str()`` first escapes its HTML.

>>> str(Fragment(p("One"), Raw("<hr>"), Element("my-tag", "Two")))
'<p>One</p><hr><my-tag>Two</my-tag>'

Every HTML tag can be imported by name except ``svg`` and ``math``; build those
and custom tags with ``Element("svg")``. Four names end in an underscore:
``input_``, ``del_``, ``map_``, and ``object_``. ``html`` adds the doctype.
Render with ``str()`` or ``encode()``.

>>> str(html(div("Hi"), lang="en"))
'<!doctype html><html lang="en"><div>Hi</div></html>'

The guides are at https://gavinw.me/htmlkit/llms-full.txt as plain text.
"""

from . import elements, tags
from .elements import *
from .tags import *

__all__ = elements.__all__ + tags.__all__
