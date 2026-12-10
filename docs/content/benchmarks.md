# Benchmarks

These benchmarks compare htmlkit with compiled, autoescaped Jinja templates, except the templates and syntax benchmarks, which measure htmlkit alone. Each comparison script checks the rendered HTML before timing it. Times are medians per complete render, in microseconds (µs); lower is better.

The results below were measured on an Apple M4 (arm64), macOS 27.2.1, with Python 3.14.3, htmlkit 26.12, Jinja 3.1.6, and MarkupSafe 3.0.4. To repeat a benchmark, run its command from the project root. Jinja is a development dependency, not an htmlkit runtime dependency.

## Simple page benchmark

```bash
uv run benchmarks/simple_page.py
```

| Renderer | µs/page |
| :--- | ---: |
| htmlkit fresh | 2.63 |
| htmlkit reused | 1.01 |
| Jinja | 2.97 |

The benchmark creates the same HTML document with htmlkit and Jinja: a head containing a UTF-8 charset meta element and a stylesheet link, followed by a heading and paragraph, with a language attribute and paragraph class. Both implementations escape dynamic text and return a complete HTML string. The script checks all three outputs against the expected HTML before timing.

The benchmark reports three paths:

- **htmlkit fresh** constructs every element with keyword attributes on each iteration.
- **htmlkit reused** prepares the static head and the HTML and paragraph attribute templates once. Each iteration constructs fresh dynamic elements, escapes the heading and message, and renders a complete page. It uses the existing immutable element API; it does not cache completed pages or dynamic text.
- **Jinja** reuses a template compiled once outside the timed section.

The reused htmlkit path and Jinja both exclude static preparation, as applications can do when reusing templates. The fresh htmlkit path is retained to show the cost of rebuilding everything. Imports, preparation, validation, and printing are excluded from the timings; there is no file or network I/O.

Results report the median time per page across five repeats of 10,000 pages using Python's `timeit` (which disables garbage collection during timing). Lower is faster. Timings depend on the machine and Python version; this small page is not representative of every workload.

## Unordered list benchmark

```bash
uv run benchmarks/unordered_list.py
```

| Renderer | µs/list (1,000 items) |
| :--- | ---: |
| htmlkit | 227.02 |
| htmlkit repeat | 63.48 |
| Jinja | 239.40 |

Creates an unordered list with 1,000 list items. The original htmlkit path uses a Python list comprehension to construct fresh `li` elements and passes them to `ul`. The **htmlkit repeat** path uses `ul(li.repeat(items))`, avoiding intermediate element objects. The Jinja path uses a template for-loop over the same input strings. All three return complete HTML strings and escape dynamic text containing `&` and angle brackets. The script checks all three outputs against independently constructed expected HTML before timing.

Like the simple page benchmark, this reports median time using five `timeit` repeats, with input preparation, Jinja compilation, validation, and printing excluded. Each repeat renders 1,000 lists rather than 10,000 pages to keep the larger workload practical. Results are in microseconds per complete list, not per item. There is no separate htmlkit reused path because the bare `ul` and `li` elements already serve as reusable templates; no static subtrees or attribute values need preparation.

## Deep nesting benchmark

```bash
uv run benchmarks/nested.py
```

Builds a fresh paragraph inside 10, 32, and 100 nested wrappers, using both a short text payload and a payload 256 times larger. Four shapes are measured:

- Identical bare `div` wrappers, preserving the original baseline.
- Alternating bare `div` and `section` wrappers.
- Alternating wrappers with a fresh `data-level` attribute at every level.
- Alternating wrappers with a trailing `span` containing the level number.

Levels count outward from zero around the paragraph. Attributes and siblings are separate cases so their costs can be distinguished. Each render includes escaping the paragraph text, constructing every wrapper, and returning the complete HTML string. No intermediate elements are retained after their parent is constructed. Real documents rarely nest deeper than 32 elements, the depth Lighthouse flags as excessive, so 100 is a stress case rather than a target.

The Jinja path uses a compiled, autoescaped template with loops that emit the opening wrappers, the escaped paragraph, and the closing wrappers. The mixed template also selects alternating tags and emits attributes or siblings as needed. It produces the same nested HTML without recursive macros or repeated subtree construction. This compares complete output generation, not equivalent component-call trees. Template compilation is excluded from both time and memory measurements, as in the other benchmarks; no completed output is cached.

Every case is checked against independently assembled expected HTML, including escaped ampersands and angle brackets, before timing. Input preparation and validation are excluded. The output reports UTF-8 output size and median time across five repeats of 100 renders, with `timeit` disabling garbage collection. Each depth and payload combination reports both htmlkit and Jinja results.

Peak memory is measured separately with `tracemalloc`, using the median of five single renders and a fresh tracing session for each sample. The final string remains alive when the peak is read. Tracing is disabled during timing, and inputs and expected strings are allocated before tracing starts. The reported peak covers traced Python allocations, not process RSS or total bytes allocated over the render's lifetime.

When an element wraps a single element with the same tag, or wraps such a run, htmlkit stores a reference to the child and a run count instead of copying the child's rendered HTML, then renders the chain once when the HTML is first read. The identical-tag chain of depth d around an escaped payload of length n costs O(d + n) copying and live storage, rather than O(d² + d·n) copying. Wrapping a single element with a different tag, such as `li(a(...))`, copies eagerly, because that is cheaper than materializing a one-level chain later. The mixed cases do not start an identical-tag run, so they expose repeated copying of the growing subtree. Peak live memory does not measure cumulative copying. For the identical-tag baseline, the remaining per-level cost is one Python call and one object allocation. On this machine, htmlkit was faster at depth 10, the renderers were within 0.3 µs at depth 32, and Jinja was faster at depth 100 for both payload sizes in that baseline. Retaining all intermediate elements would be a different memory workload.

### Identical tags

| Text chars | Depth | Output bytes | htmlkit (µs) | Jinja (µs) | htmlkit peak (KiB) | Jinja peak (KiB) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20 | 10 | 147 | 2.13 | 4.08 | 0.51 | 2.84 |
| 20 | 32 | 389 | 5.46 | 5.31 | 0.98 | 3.48 |
| 20 | 100 | 1,137 | 15.55 | 9.37 | 2.44 | 5.43 |
| 5,120 | 10 | 7,797 | 11.51 | 13.34 | 15.45 | 17.78 |
| 5,120 | 32 | 8,039 | 14.82 | 14.57 | 15.92 | 18.42 |
| 5,120 | 100 | 8,787 | 24.79 | 18.52 | 17.38 | 20.37 |

### Mixed tags

| Text chars | Depth | Output bytes | htmlkit (µs) | Jinja (µs) | htmlkit peak (KiB) | Jinja peak (KiB) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20 | 10 | 187 | 2.64 | 5.30 | 0.71 | 3.03 |
| 20 | 32 | 517 | 7.81 | 8.96 | 1.35 | 3.89 |
| 20 | 100 | 1,537 | 24.97 | 19.93 | 3.34 | 6.45 |
| 5,120 | 10 | 7,837 | 12.38 | 14.40 | 15.65 | 17.98 |
| 5,120 | 32 | 8,167 | 19.24 | 18.23 | 16.29 | 18.83 |
| 5,120 | 100 | 9,187 | 40.47 | 28.91 | 18.29 | 21.39 |

### Mixed tags with attributes

| Text chars | Depth | Output bytes | htmlkit (µs) | Jinja (µs) | htmlkit peak (KiB) | Jinja peak (KiB) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20 | 10 | 337 | 5.47 | 7.74 | 1.14 | 4.17 |
| 20 | 32 | 1,019 | 17.36 | 16.82 | 2.47 | 7.68 |
| 20 | 100 | 3,127 | 54.57 | 44.45 | 6.59 | 18.94 |
| 5,120 | 10 | 7,987 | 15.16 | 17.06 | 16.08 | 19.11 |
| 5,120 | 32 | 8,669 | 28.73 | 26.99 | 17.41 | 22.62 |
| 5,120 | 100 | 10,777 | 70.60 | 54.12 | 21.53 | 33.88 |

### Mixed tags with siblings

| Text chars | Depth | Output bytes | htmlkit (µs) | Jinja (µs) | htmlkit peak (KiB) | Jinja peak (KiB) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20 | 10 | 327 | 5.23 | 7.72 | 1.15 | 4.16 |
| 20 | 32 | 987 | 16.64 | 17.02 | 2.44 | 7.65 |
| 20 | 100 | 3,027 | 52.23 | 44.04 | 6.42 | 18.84 |
| 5,120 | 10 | 7,977 | 15.53 | 17.39 | 16.09 | 19.10 |
| 5,120 | 32 | 8,637 | 28.09 | 26.82 | 17.38 | 22.59 |
| 5,120 | 100 | 10,677 | 68.37 | 53.80 | 21.36 | 33.78 |

## Realistic page benchmark

```bash
uv run benchmarks/realistic_page.py
```

| Renderer | µs/page (12,083 bytes) |
| :--- | ---: |
| htmlkit fresh | 175.17 |
| htmlkit reused | 144.19 |
| htmlkit repeat | 54.81 |
| Jinja | 106.03 |

Builds a complete inventory page of about 12 KB: a head with charset, title, and stylesheet; a header with a five-link navigation list whose current link carries an `active` class and a heading; a main section with a 50-row, 6-column data table whose cells mix integers, escaped names, non-ASCII owners, a status class attribute, and an edit link with `&` in its URL; a form with ten label and input pairs using the boolean `required` attribute, a select with a conditionally `selected` option, a textarea, and a submit button; and a footer with a `time` element. The page has about 430 elements and 370 escaped values, so element construction dominates rather than any single long string.

The **htmlkit fresh** path builds every element with keyword attributes on each render. The **htmlkit reused** path prepares the static head, header, table head, footer, and attributed `html`, `table`, `td`, `form`, and `select` templates once, then builds the table body and form fields on each render. The **htmlkit repeat** path is the reused page with the table rows rendered from a `tr` template whose cells hold `each` placeholders, filled by one `repeat()` call. The **Jinja** path renders one compiled, autoescaped template with `for` loops and `if` conditions for the same context. Conditional attributes use `None` values in htmlkit, which omit the attribute, and `{% if %}` blocks in Jinja. All four outputs must equal independently assembled expected HTML before timing.

Results report the median time per page across five repeats of 1,000 pages, with input preparation, Jinja compilation, validation, and printing excluded. Every htmlkit element costs one Python call and one allocation, so pages with hundreds of small elements, such as table cells, are where a compiled template that emits static text in bulk has its largest advantage. Keyword attributes add to that: each attributed element normalizes its names through a cached lookup, renders the values, and allocates a new tag definition, which costs roughly three times as much as an element with only text. Preparing attributed elements once, as the reused path does with `td(class_="number")`, pays that cost outside the timed render. A bound template removes the per-element cost from the rows entirely: `repeat()` compiles the template's HTML into static pieces and slots for bound values the first time it is filled. Each batch copies the pieces once, then reuses the slots across rows. Each row calls its accessors, escapes the values, fills the slots, and joins the pieces, avoiding per-row format string parsing and argument expansion. The batch-local copy keeps recursive bindings from overwriting an outer row's content.

## Templates benchmark

```bash
uv run benchmarks/templates.py
```

| Scenario | µs/call |
| :--- | ---: |
| Build template only | 9.90 |
| Fill reused, 50 rows | 25.29 |
| Build + fill, 50 rows | 37.20 |
| Dynamic 10 columns | 46.54 |
| Nested lists | 12.74 |

Separates the costs of a `repeat()` template: building the element that holds the placeholders, compiling it, and filling it. The first three scenarios use the row template from the realistic page benchmark, a `tr` with six cells whose `each` placeholders appear as children, as a whole `href` attribute, and inside the text of a `class` attribute. It is filled from 50 named tuples whose names contain `&` and angle brackets.

- **Build template only** constructs the row element and its placeholders without filling it. Compilation is not included, because it happens the first time the template is filled.
- **Fill reused** fills a template built and compiled once outside the timing, as an application does with a module-level template.
- **Build + fill** builds, compiles, and fills the template on every call, as a function that creates its template inline does.
- **Dynamic 10 columns** builds a row from a list of ten `each[column]` placeholders with `td.repeat()`, then fills it from 50 tuples of ten strings. The template is built on every call.
- **Nested lists** fills an `li` template from ten groups, where a callback placeholder returns `li.repeat()` over each group's five items. The template is built on every call.

Filling the reused template costs about 0.5 µs per row. Building and compiling it adds about 12 µs, roughly the cost of filling 24 more rows, so a template built inline costs about 47% more than a reused one at 50 rows. Nearly all of that is building the elements; compiling the built template takes about 2 µs.

Unlike the other benchmarks, this one has no Jinja comparison and does not check its output before timing. Results report the median time per call across five repeats of 2,000 calls, with input preparation and printing excluded. Every scenario except the first returns the rendered HTML as a string.

## Escaping benchmark

```bash
uv run benchmarks/escaping.py
```

Renders an article with a heading and 50 paragraphs, sweeping exact paragraph lengths of 16, 256, and 600 characters to cover short, medium, and long text. Text is repeated and truncated without adding index prefixes or trimming whitespace, so the printed character count is the actual length passed to the escaper, not its UTF-8 size. Short cases include element-construction overhead; these are complete article benchmarks, not isolated escaper timings.

Three text variants cover clean ASCII, prose with an occasional `&`, and non-ASCII text dense with all five escaped characters (`&`, `<`, `>`, double quote, and apostrophe). The **htmlkit** path builds a `p` element per paragraph, **htmlkit repeat** uses `p.repeat(paragraphs)`, and **Jinja** renders a compiled, autoescaped template with a `for` loop. Each variant is checked against independently escaped expected HTML before timing.

htmlkit and Jinja use the same escaping conventions, so their output is identical, including `&#34;` and `&#39;` for quotes. htmlkit calls markupsafe's C escaper directly for every string, so escaping itself costs the same single pass in both libraries and the difference comes from per-paragraph overhead: a `p` element call and allocation in htmlkit versus a loop iteration and template output in Jinja. For 600-character paragraphs containing all five specials, htmlkit and Jinja took nearly the same time, while `p.repeat` was faster. Results report UTF-8 output size in decimal KB and median time per article across five repeats of 1,000 articles, with input preparation, Jinja compilation, validation, and printing excluded.

### ASCII, no specials

| Chars/paragraph | Output (KB) | htmlkit (µs) | htmlkit repeat (µs) | Jinja (µs) |
| ---: | ---: | ---: | ---: | ---: |
| 16 | 1.2 | 10.45 | 2.80 | 13.71 |
| 256 | 13.2 | 22.49 | 14.48 | 25.60 |
| 600 | 30.4 | 40.45 | 31.34 | 43.02 |

### Prose, occasional `&`

| Chars/paragraph | Output (KB) | htmlkit (µs) | htmlkit repeat (µs) | Jinja (µs) |
| ---: | ---: | ---: | ---: | ---: |
| 16 | 1.4 | 11.64 | 3.93 | 15.13 |
| 256 | 14.0 | 32.33 | 24.57 | 36.24 |
| 600 | 32.4 | 65.02 | 55.06 | 67.21 |

### All five specials

| Chars/paragraph | Output (KB) | htmlkit (µs) | htmlkit repeat (µs) | Jinja (µs) |
| ---: | ---: | ---: | ---: | ---: |
| 16 | 2.6 | 12.38 | 4.34 | 15.42 |
| 256 | 32.8 | 41.05 | 30.63 | 43.42 |
| 600 | 75.6 | 81.21 | 69.37 | 81.23 |

## Attributes benchmark

```bash
uv run benchmarks/attributes.py
```

| Variant | Attributes | Output (KB) | htmlkit (µs) | Jinja (µs) |
| :--- | ---: | ---: | ---: | ---: |
| No attributes | 0 | 2.6 | 22.86 | 28.66 |
| Six attributes | 6 | 17.0 | 118.21 | 102.92 |
| Six, three prepared | 6 | 17.0 | 100.95 | 102.53 |
| Mixed value types | 8 | 9.4 | 145.56 | 109.61 |
| Eight from dict | 8 | 21.8 | 136.03 | 551.64 |
| Eight from dict, cache full | 8 | 21.8 | 296.96 | 553.42 |

Renders 100 elements inside a `div`, varying only how their keyword attributes are passed, so the cost of attributes can be separated from the cost of elements:

- **No attributes** renders `a` elements with text only, as a baseline.
- **Six attributes** passes six string attributes to each `a` element, including a URL with `&` and a title with double quotes that need escaping.
- **Six, three prepared** produces the same output by adding `href`, `id`, and `title` to a prepared `a(class_="nav-link", rel="noopener", target="_blank")`.
- **Mixed value types** renders `input` elements with string, integer, float, `True`, `False`, and `None` values, so boolean attributes appear or disappear and `None` omits the attribute. Jinja uses `{% if %}` blocks for the same result.
- **Eight from dict** unpacks a dictionary of eight `data-*` attributes per element with `div(**attributes)`. Jinja uses its `xmlattr` filter, its usual way of rendering attributes from a dictionary.
- **Eight from dict, cache full** repeats that with attribute names of the same length that are first used after 2,000 other generated names. htmlkit caches the normalized name for each keyword it sees, up to a limit that bounds memory, so these names are validated with a regular expression on every call. This models an application that generates many distinct attribute names at runtime.

Every variant is checked against independently escaped expected HTML before timing. Results report the median time per render across five repeats of 1,000 renders, with input preparation, Jinja compilation, validation, and printing excluded.

Each string attribute adds about 0.16 µs per element, which is why Jinja, writing static attribute text in bulk, is faster once elements carry several attributes. Adding attributes to a prepared element is about 15% faster than passing them all: the inherited attributes are already rendered in the prepared opening tag, so htmlkit renders only the new ones after them. A new attribute that overrides an inherited one keeps the inherited attribute's position, so that call renders the whole set again and saves nothing. Unpacking a dictionary is about 4 times faster than Jinja's `xmlattr` filter, which validates every key on each render. Once the name cache is full, new names take about 2.2 times as long, but remain faster than `xmlattr`.

## Syntax benchmark

```bash
uv run benchmarks/syntax.py
```

| Variant | Keywords (µs) | Chained call (µs) | Subscript (µs) |
| :--- | ---: | ---: | ---: |
| Text, two attributes | 56.43 | 70.81 | 72.68 |
| Three elements, two attributes | 65.13 | 79.90 | 84.87 |
| Text, no attributes | 22.78 | 33.74 | 24.08 |

Renders 100 elements inside a `div`, varying only the syntax used to pass each element's children, to compare the three forms described in [updating an element](elements.html).

**Keywords** passes the children first and the attributes as keywords:

```python
p("Hello there", class_="intro", id=id_)
```

**Chained call** sets the attributes first and passes the children in a second call:

```python
p(class_="intro", id=id_)("Hello there")
```

**Subscript** sets the attributes first and passes the children in square brackets:

```python
p(class_="intro", id=id_)["Hello there"]
```

The first variant gives each `p` element a text child that needs escaping, a static class, and a different `id`. The second gives each `div` three prepared `span` children with the same two attributes, so only the passing of several children is timed. The third drops the attributes and compares `p(text)`, `p()(text)`, and `p[text]`.

Every form is checked against independently escaped expected HTML before timing. Results report the median time per render across five repeats of 1,000 renders, with input and child preparation, validation, and printing excluded. Jinja is not measured, because the three forms differ only in htmlkit.

Writing attributes first costs about 0.15 µs more per element with either a second call or square brackets, because the first call builds an element with no children before the second step adds them. Square brackets take about as long as a second call for one child and about 6% longer for three, which arrive as a tuple that is unpacked into a call. Without attributes, square brackets on a bare tag cost about the same as a call, and the empty call in `p()(text)` adds about 0.11 µs, because an element without children is returned as it is. Preparing the attributes once and reusing the element, as in the attributes benchmark, avoids the extra cost in both forms.

## Scaling benchmark

```bash
uv run benchmarks/scaling.py
```

### Table row time

| Rows | Output (KB) | htmlkit (µs/row) | htmlkit repeat (µs/row) | Jinja (µs/row) |
| ---: | ---: | ---: | ---: | ---: |
| 10 | 1.4 | 1.698 | 0.497 | 1.291 |
| 100 | 14.1 | 1.635 | 0.417 | 1.019 |
| 1,000 | 144.6 | 1.651 | 0.413 | 1.002 |
| 10,000 | 1,485.6 | 1.684 | 0.419 | 1.033 |

### Table row memory

| Rows | htmlkit peak (KiB) | htmlkit repeat peak (KiB) | Jinja peak (KiB) |
| ---: | ---: | ---: | ---: |
| 10 | 4.1 | 3.5 | 8.3 |
| 100 | 39.5 | 32.6 | 62.9 |
| 1,000 | 402.2 | 331.3 | 612.5 |
| 10,000 | 4,093.2 | 3,385.3 | 6,225.1 |

### Tree shape time

| Branching | Depth | Elements | Output (KB) | htmlkit (µs) | Jinja (µs) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 4,096 | 1 | 4,097 | 122.9 | 953.00 | 1,432.96 |
| 64 | 2 | 4,161 | 123.6 | 1,007.96 | 1,580.56 |
| 16 | 3 | 4,369 | 125.9 | 1,108.67 | 1,915.93 |
| 8 | 4 | 4,681 | 129.3 | 1,221.18 | 2,397.31 |
| 4 | 6 | 5,461 | 137.9 | 1,564.13 | 3,464.69 |
| 2 | 12 | 8,191 | 167.9 | 2,511.09 | 7,301.54 |

### Tree shape memory

| Branching | Depth | htmlkit peak (KiB) | Jinja peak (KiB) |
| ---: | ---: | ---: | ---: |
| 4,096 | 1 | 724.6 | 767.2 |
| 64 | 2 | 249.1 | 371.6 |
| 16 | 3 | 247.9 | 373.8 |
| 8 | 4 | 253.7 | 383.1 |
| 4 | 6 | 269.9 | 407.9 |
| 2 | 12 | 328.5 | 495.9 |

The other benchmarks render one fixed size. This one checks how cost grows with the size and shape of a document, where a renderer that copies or retains more than it needs would show a rising cost per row or a peak memory out of proportion to the output.

The **table rows** sweep renders a table of 10 to 10,000 rows, each with an integer, an escaped name, an email address, and an edit link whose URL contains `&`. The **htmlkit** path builds every row and cell element, **htmlkit repeat** fills a `tr` template prepared once, and **Jinja** renders a compiled template with a `for` loop. Each repeat renders 100,000 rows in total, as 10,000 tables of 10 rows down to 10 tables of 10,000 rows, and the table reports the median time per row.

The **tree shapes** sweep renders trees of 4,096 escaped `p` leaves, from a single `div` holding all of them to a binary tree 12 levels deep. Inner nodes are `div` elements. htmlkit renders the tree with a recursive function, as an application does with components that call child components, and Jinja uses a recursive `for` loop. The table reports the median time per tree across five repeats of 20 renders.

Peak memory is measured as in the deep nesting benchmark: the median of five single renders, each in a fresh `tracemalloc` session, with the final string still alive. Every case is checked against independently assembled expected HTML before timing, and inputs, Jinja compilation, and validation are excluded.

All three renderers scale linearly with table length: time per row stays flat from 10 to 10,000 rows, and peak memory grows in proportion to the output, at about 2.8 times the output size for htmlkit and 4.3 times for Jinja. For trees, each element stores its rendered HTML, so a parent copies its children's HTML when it is built, and a leaf's HTML is copied once per level above it. Going from one level to twelve doubles the element count and multiplies htmlkit's time by about 2.6, while Jinja's recursive loop, which also renders each level into an intermediate string, slows down more than fivefold. The single wide level has the highest peak memory for both renderers, because all 4,096 leaves are alive in one list before their parent joins them.
