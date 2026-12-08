# Lists and fragments

Use `repeat()` to create one element per item, sharing the same attributes:

```python
from htmlkit import ul, li

items = ul(li.repeat(["Apples", "Pears & peaches"]))

row = li(class_="result")
results = ul(row.repeat(["Alice", "Bob"]))
```

Note that `repeat()` returns a `Fragment` and void elements do not support it unless they hold placeholders, as described next.

For rows with several values per item, build the element once with `each` placeholders and let `repeat()` fill them from every item. `each` stands for the item being rendered: `each.name` reads its name attribute, `each[key]` indexes it, `each(callable)` calls a function with it, and `each` alone, used as a child, is the item itself. Placeholders are string subclasses that retain their accessors. Use them directly as children or attribute values, or combine them with `+`:

```python
from dataclasses import dataclass

from htmlkit import a, each, table, tbody, td, th, thead, tr


@dataclass
class Item:
    name: str
    status: str
    href: str
    archived: bool


items = [
    Item(name="Widget", status="active", href="/items/1", archived=False),
    Item(name="Gizmo", status="paused", href="/items/2", archived=True),
]

row = tr(
    td(each.name, class_="status " + each.status),
    td(a("Edit", href=each.href), hidden=each.archived),
)

page = table(
    thead(tr(th("Name"), th("Action"))),
    tbody(row.repeat(items)),
)

print(page)
```

The print output, shown here with formatting added, fills the template once per item:

```html
<table>
  <thead>
    <tr>
      <th>Name</th>
      <th>Action</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td class="status active">Widget</td>
      <td><a href="/items/1">Edit</a></td>
    </tr>
    <tr>
      <td class="status paused">Gizmo</td>
      <td hidden><a href="/items/2">Edit</a></td>
    </tr>
  </tbody>
</table>
```

A whole bound attribute follows the usual rules: `None` and `False` omit it, and `True` renders only its name, as hidden does above. These rules apply only when the placeholder is the entire attribute value. A placeholder joined to other text with `+` is filled in as text: `None` adds nothing, and every other value is converted with `str()`, so `True` and `False` appear as the words `True` and `False`.

`each("owner.name")` reads a dotted path, and `bind()` is the function behind `each` for code that prefers it. A template's HTML is compiled on its first `repeat()`, so rows cost far less than building each element; an element with placeholders is meant for `repeat()`, and rendering it directly leaves the placeholders in the output.

`each` alone is the item only as a child. It is not a string, so it cannot be an attribute value or be joined with `+`. Call `bind()` with no argument for the item itself in those places:

```python
from htmlkit import bind, each, li, option

str(option(each, value=bind()).repeat(["red", "blue"]))
# '<option value="red">red</option><option value="blue">blue</option>'

str(li(each, class_="tag tag-" + bind()).repeat(["new", "sale"]))
# '<li class="tag tag-new">new</li><li class="tag tag-sale">sale</li>'
```

Bound values are escaped like children, so an element or a `repeat()` result can be bound to nest loops. Return the inner `repeat()` from a callback:

```python
from htmlkit import each, h2, li, section, ul

groups = [
    {"title": "Fruit", "items": ["Apples", "Pears"]},
    {"title": "Nuts", "items": ["Almonds"]},
]

group = section(
    h2(each["title"]),
    ul(each(lambda group: li.repeat(group["items"]))),
)

print(group.repeat(groups))
```

The print output, shown here with formatting added, has one section per group and one list item per inner item:

```html
<section>
  <h2>Fruit</h2>
  <ul>
    <li>Apples</li>
    <li>Pears</li>
  </ul>
</section>
<section>
  <h2>Nuts</h2>
  <ul>
    <li>Almonds</li>
  </ul>
</section>
```

Placeholders and templates keep their callbacks alive for reuse. Once they are discarded, htmlkit no longer retains the callbacks or their captured objects; completed `repeat()` results do not retain them. Use `+` rather than f-strings, `str.join()`, or other operations that discard the string subclass and its accessor references. A placeholder that has lost its accessor reference is rendered as plain text, as is any text that only looks like a placeholder. Alternatively, put string formatting inside a callback, such as `each(lambda item: f"status {item.status}")`.

Use `Fragment` to group children without a wrapping tag, or `from_iterable()` to collect a generator:

```python
from htmlkit import Fragment, h1, p

content = Fragment(h1("Welcome"), p("A & B"))
paragraphs = Fragment.from_iterable(p(name) for name in ["Alice", "Bob"])
```

Both `repeat()` and `from_iterable()` consume their input immediately.
