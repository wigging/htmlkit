# Trusted HTML

Use `Raw` for trusted markup that must not be escaped, such as scripts and styles:

```python
from htmlkit import Raw, head, script, style

head(
    style(Raw("body > main { margin: 0 auto }")),
    script(Raw("if (a < b && c) { go(); }")),
)
```

`Raw` is not sanitized. Child objects with an `__html__()` method also bypass escaping. The `Element`, `Fragment`, and `Raw` objects support this protocol for use with MarkupSafe and Jinja. Pass elements, fragments, and `Raw` directly as children. Converting them to `str` first causes their HTML to be escaped again.

## Working with MarkupSafe and Jinja

The protocol works in both directions. A MarkupSafe `Markup` string, or any object with an `__html__()` method, is inserted as a child without escaping, while ordinary strings beside it are still escaped:

```python
from markupsafe import Markup

from htmlkit import p

str(p(Markup("<b>safe</b>"), " <unsafe>"))
# '<p><b>safe</b> &lt;unsafe&gt;</p>'
```

An autoescaping Jinja template inserts an element, fragment, or `Raw` without the `safe` filter, so htmlkit components can be used inside existing templates:

```python
from jinja2 import Environment

from htmlkit import p

template = Environment(autoescape=True).from_string("<main>{{ content }}</main>")

template.render(content=p("A & B"))
# '<main><p>A &amp; B</p></main>'
```

To give your own class the same behavior, see the `SupportsHtml` protocol in [components and typing](components.html).

## Working with Django

Django's `format_html()` uses the same protocol, so it inserts an element, fragment, or `Raw` without escaping it. Django's template engine converts an object to a string before it looks for `__html__()`, so a template needs the `safe` filter:

```html
<main>{{ content|safe }}</main>
```

Without the filter, autoescaping shows the markup as text.
