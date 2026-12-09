# htmlkit

Write HTML in Python.

The htmlkit package allows developers (and agents) to write HTML in Python without using a template language like Jinja. Web page components and layouts can be defined as plain Python variables or functions. This allows familiar Python tools like linters, formatters, and debuggers to be leveraged for efficient code development. Use htmlkit to improve the experience of generating HTML with popular web frameworks such as FastAPI, Flask, Django, and Quart.

```python
from htmlkit import body, h1, head, html, p, title

page = html(
    head(title("Hello from Python")),
    body(
        h1("Hello from Python", id="banner", style="font-style: italic;"),
        p("Write HTML in Python with htmlkit.", class_="intro"),
    ),
    lang="en",
)

print(page)
```

The output, formatted here for readability, is:

```html
<!doctype html>
<html lang="en">
  <head>
    <title>Hello from Python</title>
  </head>
  <body>
    <h1 id="banner" style="font-style: italic;">Hello from Python</h1>
    <p class="intro">Write HTML in Python with htmlkit.</p>
  </body>
</html>
```

Attributes can follow the content as keywords, or come first as they do in HTML, with the content in a second call or in square brackets. The paragraph above can be written in three ways that build the same element:

```python
# Keyword
p("Write HTML in Python with htmlkit.", class_="intro")

# Chained call
p(class_="intro")("Write HTML in Python with htmlkit.")

# Subscript
p(class_="intro")["Write HTML in Python with htmlkit."]
```

## Installation

Requires Python 3.14 or newer.

Install htmlkit with the awesome [uv](https://docs.astral.sh/uv/) package manager:

```bash
uv add htmlkit
```

Or with pip:

```bash
pip install htmlkit
```

Or install the development version directly from GitHub:

```bash
uv add git+https://github.com/wigging/htmlkit
```

## Building these docs

The documentation content lives in `docs/content/` as Markdown files in the GitHub repository. Run the `build.py` script to build the documentation as HTML files:

```bash
cd htmlkit
uv run docs/build.py
```

Each Markdown file becomes an HTML page in `docs/`, using the shared htmlkit layout defined in `layout.py`. Open `docs/index.html` in your web browser to view the built documentation.

## Contributing

See the [contributing guide](https://github.com/wigging/htmlkit/blob/main/CONTRIBUTING.md) for how to report a bug, run the checks, or submit a pull request.
