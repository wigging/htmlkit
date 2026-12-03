# Elements and content

Use `class_`, `input_`, `map_`, `object_`, and `del_` for the corresponding HTML tags that conflict with reserved Python objects; svg and math are not included. For custom tags, import `Element` and use `Element("my-widget", "Text")`. Void elements such as `meta`, `link`, and `input` do not accept children.

Children can be text, integers, elements, fragments, or nested lists and tuples. `None`, `True`, and `False` render nothing. Text and attribute values are escaped automatically: `&`, `<`, `>`, `"`, and `'` become `&amp;`, `&lt;`, `&gt;`, `&#34;`, and `&#39;`, as shown below:

```python
from htmlkit import p

str(p("A < B & C"))
# '<p>A &lt; B &amp; C</p>'

str(p("Note", class_="note", data_id=7))
# '<p class="note" data-id="7">Note</p>'
```

Because `None`, `True`, and `False` render nothing, use `and` or an inline `if` to include a child only when a condition holds:

```python
from htmlkit import div, p

error = None
str(div(error and p(error)))
# '<div></div>'

error = "Enter a valid email address."
str(div(error and p(error)))
# '<div><p>Enter a valid email address.</p></div>'
```

Attributes are keywords, not positional mappings. A trailing underscore is stripped, then internal underscores become hyphens: `class_` becomes `class`, `for_` becomes `for`, `data_id` becomes `data-id`, and `http_equiv` becomes `http-equiv`. Attribute names become lowercase, so `ID` and `id` refer to the same attribute. `True` adds a bare attribute; `False` and `None` omit it. Supplying two keywords that normalize to the same attribute name raises `TypeError`. String, integer, and floating-point attribute values are supported; numbers use Python's `str()` representation, for example `step=0.01` becomes `step="0.01"`. Tag names, attribute names, and executable attribute values must be trusted: escaping is not sanitization.

Attribute names that are not valid Python keywords, such as the Alpine.js `@click`, can be passed by unpacking a dictionary. A lone underscore is kept as written for the hyperscript `_` attribute:

```python
from htmlkit import button

str(button("Save", **{"@click": "save()"}))
# '<button @click="save()">Save</button>'

str(button("Menu", _="on click toggle .open"))
# '<button _="on click toggle .open">Menu</button>'
```

Use `comment()` for an HTML comment that is visible in the page source. Its text is not escaped, and every `--` is removed so the text cannot end the comment early:

```python
from htmlkit import comment, div

str(div(comment("Built by build.py"), "Hello"))
# '<div><!-- Built by build.py -->Hello</div>'
```

Render with `str(element)` or `print(element)`. The `html` element adds the HTML5 doctype. HTML parsers drop one newline at the start of `pre` and `textarea` content, so htmlkit adds another when the content starts with a newline or a carriage return, which parsers also read as a newline, or with a placeholder that might fill one in. Calling an existing element creates a new one, merging attributes and replacing children.

To write attributes before content, as they appear in HTML, set the attributes first and then call the element with its children:

```python
from htmlkit import div, p

ex1 = p(class_="card my-12")("hello there!")
str(ex1)
# '<p class="card my-12">hello there!</p>'

ex2 = div(class_="card")(p("First"), p("Second"))
str(ex2)
# '<div class="card"><p>First</p><p>Second</p></div>'
```

Chaining makes one extra call, so it is slightly slower than passing attributes after the children. To reuse the same attributes, build the element once and call it for each child; its attributes render only once, which is faster than either form:

```python
card = p(class_="card my-12")

str(card("First"))
# '<p class="card my-12">First</p>'

str(card("Second"))
# '<p class="card my-12">Second</p>'
```
