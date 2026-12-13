# Agent guidance

htmlkit is a new package, so a coding agent has seen little of it and tends to guess from other HTML libraries. This page covers what to give an agent that works in a project using htmlkit, and how htmlkit differs from the libraries it is most often mistaken for.

## Project instructions

Paste this into `AGENTS.md`, `CLAUDE.md`, or whichever instructions file your agent reads:

```markdown
## htmlkit

This project builds HTML with htmlkit instead of a template language. Before
writing htmlkit code, run `python -c "import htmlkit; print(htmlkit.__doc__)"`
for the rules, or read https://gavinw.me/htmlkit/llms-full.txt for the guides.

- Children are positional and attributes are keywords:
  `div(p("Hi"), class_="card")`.
- Write `class_` and `for_`. Other underscores become hyphens, as in `hx_get`,
  `data_id`, and `aria_label`. Unpack a dictionary for any other name, such as
  `**{"@click": "save()"}`.
- Text and attribute values are escaped. Wrap trusted markup in `Raw()`, and
  pass elements as children without calling `str()` on them first.
- Pass a list rather than a generator: `ul([li(name) for name in names])`, or
  `ul(li.repeat(names))`.
- `None`, `True`, and `False` children render nothing, so `error and p(error)`
  adds a child only when there is an error. Format a float as text.
- The tags that clash with Python names are `input_`, `del_`, `map_`, and
  `object_`. Build any other tag with `Element("my-tag")`.
- Elements are immutable. Render one with `str(page)`, or pass it directly to
  the `HTMLResponse` of FastAPI and Starlette.
- Run the type checker after editing. htmlkit is fully typed, and its error
  messages name the fix.
```

## Where an agent can read the docs

The package docstring is a short reference that ships with the installed package, so it matches the installed version and works without network access:

```bash
python -c "import htmlkit; print(htmlkit.__doc__)"
```

The guides are also published as plain text, which costs an agent far less to read than the HTML pages:

- [llms.txt](https://gavinw.me/htmlkit/llms.txt) lists every guide with a one-line summary.
- [llms-full.txt](https://gavinw.me/htmlkit/llms-full.txt) holds the guides in a single file.
- Each page is available as Markdown by replacing `.html` with `.md` in its address, such as [elements.md](https://gavinw.me/htmlkit/elements.md).

## Preferred syntax

An element can be written in three ways, as shown in [elements and content](elements.html). An agent left to choose will mix them, so state the one your project uses. Without a convention of your own, these defaults suit most code:

- Pass the children first and the attributes after them, as in `p("Saved", class_="note")`. This form is slightly faster than the other two.
- Set the attributes first for an element whose children span several lines, as in `div(class_="card")(h2("Title"), p("Text"))`, so the attributes stay next to the tag.
- Keep square brackets for code that already uses them.

## Differences from other libraries

htmlkit resembles htpy, FastHTML, and dominate closely enough that their habits carry over and produce the wrong HTML or an error. The table shows where they differ:

| | htmlkit | htpy | FastHTML | dominate |
|---|---|---|---|---|
| Tag names | `div`, `input_` | `div`, `input` | `Div`, `Input` | `div`, `input_` |
| Children | Call arguments, or `[]` | `[]` only | Call arguments | Call arguments, a `with` block, or `+=` |
| Class attribute | `class_` | `class_`, or `div(".card")` | `cls` | `cls` or `className` |
| For attribute | `for_` | `for_` | `fr` or `_for` | `fr` or `_for` |
| `hx_get` renders as | `hx-get` | `hx-get` | `hx-get` | `hx_get` |
| Dictionary of attributes | Unpacked with `**` | Passed as an argument | Unpacked with `**` | Unpacked with `**` |
| Generator as a child | `TypeError` | Rendered | Rendered | Rendered |
| Float as a child | `TypeError` | `TypeError` | Rendered | Rendered |
| `None` as a child | Renders nothing | Renders nothing | Renders nothing | `ValueError` |
| Trusted HTML | `Raw()` | `markupsafe.Markup()` | `NotStr()` | `dominate.util.raw()` |
| Rendering | `str(element)` | `str(element)` | `to_xml(element)` | `element.render()` |
| Doctype | Added by `html` | Added by `html` | Added by `Html` | Added by `dominate.document` |
| Elements | Immutable | Immutable | Mutable | Mutable |

htmlkit rejects `className` and `cls` with a `ValueError` that points to `class_`, and `htmlFor` with one that points to `for_`, so those spellings never reach the page as unknown attributes. The other mistakes that raise are listed under errors in [elements and content](elements.html).
