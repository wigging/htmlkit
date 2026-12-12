# Elements and content

Use `class_`, `input_`, `map_`, `object_`, and `del_` for the corresponding HTML tags that conflict with reserved Python objects; svg and math are not included. For custom tags, import `Element` and use `Element("my-widget", "Text")`. Void elements such as `meta`, `link`, and `input` do not accept children.

Children can be text, integers, elements, fragments, or nested lists and tuples. Floating-point numbers are attribute values only, so format one as text, such as `f"{price:.2f}"`, to use it as a child. `None`, `True`, and `False` render nothing. Text and attribute values are escaped automatically: `&`, `<`, `>`, `"`, and `'` become `&amp;`, `&lt;`, `&gt;`, `&#34;`, and `&#39;`, as shown below:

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

Attributes are keywords, not positional mappings. One trailing underscore is stripped, then the remaining underscores become hyphens: `class_` becomes `class`, `for_` becomes `for`, `data_id` becomes `data-id`, and `http_equiv` becomes `http-equiv`. Attribute names become lowercase, so `ID` and `id` refer to the same attribute. `True` adds a bare attribute; `False` and `None` omit it. Supplying two keywords that normalize to the same attribute name raises `TypeError`. String, integer, and floating-point attribute values are supported; numbers use Python's `str()` representation, for example `step=0.01` becomes `step="0.01"`. Tag names, attribute names, and executable attribute values must be trusted: escaping is not sanitization.

Attribute names that are not valid Python keywords, such as the Alpine.js `@click`, can be passed by unpacking a dictionary. Names with colons and periods, such as `xml:lang` and `x-on:click.prevent`, work the same way. A lone underscore is kept as written for the hyperscript `_` attribute:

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

Render with `str(element)` or `print(element)`, or call `encode()` for bytes as described in [rendered objects](objects.html). The `html` element adds the HTML5 doctype wherever it appears, even inside another element or a `Fragment`, so use it only as the document root. HTML parsers drop one newline at the start of `pre`, `textarea`, and the obsolete `listing` content, so htmlkit adds another when the content starts with a newline or a carriage return, which parsers also read as a newline, or with a placeholder that might fill one in.

## Updating an element

Calling an existing element creates a new one, merging attributes and replacing children. The original is unchanged. A new attribute is added after the existing ones, an attribute that is already set keeps its position and takes the new value, and `None` or `False` removes it. The children are always replaced, so a call with only attributes returns an element with no children:

```python
from htmlkit import p

note = p("Saved", class_="note", id="status")

str(note("Saved", class_="alert", title="Done"))
# '<p class="alert" id="status" title="Done">Saved</p>'

str(note("Saved", class_=None))
# '<p id="status">Saved</p>'

str(note(hidden=True))
# '<p class="note" id="status" hidden></p>'

str(note)
# '<p class="note" id="status">Saved</p>'
```

To write attributes before content, as they appear in HTML, set the attributes first and then pass the children in a second call or in square brackets. All three forms below build the same element:

```python
from htmlkit import div, p

str(p("Hello & welcome", class_="intro", id="main"))
# '<p class="intro" id="main">Hello &amp; welcome</p>'

str(p(class_="intro", id="main")("Hello & welcome"))
# '<p class="intro" id="main">Hello &amp; welcome</p>'

str(p(class_="intro", id="main")["Hello & welcome"])
# '<p class="intro" id="main">Hello &amp; welcome</p>'

str(div(class_="card")[p("First"), p("Second")])
# '<div class="card"><p>First</p><p>Second</p></div>'
```

Square brackets take children only and replace the existing ones, as a call does. Either form takes one extra step, so it is slightly slower than passing attributes after the children, as measured in the [syntax benchmark](benchmarks.html). To reuse the same attributes, build the element once and call it for each child; its attributes render only once, which is faster than either form:

```python
card = p(class_="card my-12")

str(card("First"))
# '<p class="card my-12">First</p>'

str(card("Second"))
# '<p class="card my-12">Second</p>'
```

## Available tags

htmlkit provides every conforming element in the [HTML Living Standard](https://html.spec.whatwg.org/multipage/indices.html) element index, apart from `svg` and `math`. Any other tag, including a custom element, can be built with `Element("tag-name")`.

## Errors

Names and values are checked when an element is built, so a mistake raises an exception at the call instead of producing broken HTML.

A `ValueError` is raised when:

- A tag name is not a lowercase letter followed by lowercase letters, digits, or hyphens.
- An attribute name does not start with a letter, a colon, or `@`, or it continues with anything other than letters, digits, hyphens, periods, and colons.
- An attribute is named `className` or `cls` instead of `class_`, or `htmlFor` instead of `for_`, in any letter case. Other libraries use these spellings, but they are not HTML attributes.
- A void element is given a child, including `None` or an empty string.

A `TypeError` is raised when:

- A child is a float, bytes, a generator, a dictionary, or any other unsupported object.
- An attribute value is not a string, integer, float, boolean, or `None`.
- Two keywords normalize to the same attribute name.
- `Raw()` or `comment()` is given something other than a string.

```python
from htmlkit import Element, br, p

Element("My_Widget")
# ValueError: Invalid HTML tag name: 'My_Widget'

p(**{"on click": "save()"})
# ValueError: Invalid HTML attribute name: 'on click'

br("text")
# ValueError: The br element cannot have children

p("Hello", className="intro")
# ValueError: Invalid HTML attribute name: 'className'; use class_ instead

p(1.5)
# TypeError: Unsupported HTML child: float; format it as text, such as f"{value:.2f}"

p(name for name in ["Alice", "Bob"])
# TypeError: Unsupported HTML child: generator; collect it in a list or pass it to Fragment.from_iterable()

p(title=["a", "b"])
# TypeError: Unsupported HTML attribute value: list; join the values into one string, such as " ".join(values)

p({"class": "intro"})
# TypeError: Pass attributes as keywords, such as class_="intro", not dictionaries
```

The messages name the fix where there is a usual one. Passing a generator to `Fragment.from_iterable()` and collecting it in a list are both described in [lists and fragments](lists-and-fragments.html).
