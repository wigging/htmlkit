# Components and typing

A component is a Python function that returns an element or a fragment. There is no base class and nothing to register: pass arguments in, return HTML objects, and call the function wherever a child is accepted.

```python
from htmlkit import (
    Attribute,
    Child,
    Element,
    Fragment,
    a,
    body,
    div,
    h1,
    h2,
    head,
    html,
    main,
    meta,
    nav,
    title,
)


def card(heading: str, *children: Child, **attributes: Attribute) -> Element:
    """Wrap children in a card with a heading."""
    return div(h2(heading), *children, class_="card", **attributes)


def layout(page_title: str, content: Child) -> Element:
    """Build a complete page around the content."""
    return html(
        head(meta(charset="utf-8"), title(page_title)),
        body(nav(a("Home", href="/")), main(h1(page_title), content)),
        lang="en",
    )


page = layout(
    "Dashboard",
    Fragment(
        card("Users", "42 active", id="users"),
        card("Errors", "None today"),
    ),
)

print(page)
```

The output, formatted here for readability, is:

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>Dashboard</title>
  </head>
  <body>
    <nav><a href="/">Home</a></nav>
    <main>
      <h1>Dashboard</h1>
      <div class="card" id="users"><h2>Users</h2>42 active</div>
      <div class="card"><h2>Errors</h2>None today</div>
    </main>
  </body>
</html>
```

Parts of a page that never change can be plain module-level variables instead of functions. Elements are immutable, as described in [rendered objects](objects.html), so one `nav` or `head` built at import time can be shared by every page.

## Type annotations

htmlkit is fully annotated and ships a `py.typed` marker, so type checkers such as ty, mypy, and Pyright check calls into it without extra stubs. Three names are exported for annotating your own components:

- `Child` is anything accepted as a child: text, integers, elements, fragments, `Raw`, `None`, objects with `__html__()`, and nested lists and tuples of these.
- `Attribute` is an attribute value: a string, integer, float, boolean, or `None`.
- `SupportsHtml` is a protocol for any object with an `__html__()` method.

Annotate return values with `Element` or `Fragment`. `repeat()`, `Fragment.from_iterable()`, and `comment()` all return a `Fragment`.

You can pass a `list[str]` or `list[Element]` directly to a component that accepts `Child`. In the [snapshot example](objects.html), Python type checkers infer `list[Element]` for `rows`, so `ul(rows)` needs no extra annotation.

## The HTML protocol

Any object with an `__html__()` method can be a child, and its HTML is inserted without escaping. Give a class this method to make its instances renderable. Building the result with htmlkit keeps the escaping in place:

```python
from dataclasses import dataclass

from htmlkit import p, span


@dataclass
class Badge:
    label: str

    def __html__(self) -> str:
        return str(span(self.label, class_="badge"))


str(p("Status: ", Badge("New & improved")))
# '<p>Status: <span class="badge">New &amp; improved</span></p>'
```

A string returned from `__html__()` is trusted in the same way as `Raw`, so do not build it from unescaped user input.

## Import styles

Every tag can be imported by name, read from the package, or read from the `htmlkit.tags` module. All three give the same objects:

```python
import htmlkit as h
from htmlkit import div, p, tags

div(p("Hi")) == h.div(h.p("Hi")) == tags.div(tags.p("Hi"))
# True
```

`from htmlkit import *` also works, but it brings in more than a hundred short names such as `a`, `i`, `code`, `time`, and `main`, which can replace variables and modules of the same name. Prefer named imports or a namespace in larger modules. The available tags are described in [elements and content](elements.html).
