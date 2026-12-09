# Benchmarks

These benchmarks compare htmlkit with compiled, autoescaped Jinja templates, except the templates and syntax benchmarks, which measure htmlkit alone. Each comparison script checks the rendered HTML before timing it. Times are medians per complete render, in microseconds (µs); lower is better.

The results below were measured on an Apple M4 (arm64), macOS 27.2.1, with Python 3.14.3, htmlkit 26.11, Jinja 3.1.6, and MarkupSafe 3.0.4. To repeat a benchmark, run its command from the project root. Jinja is a development dependency, not an htmlkit runtime dependency.

## Simple page benchmark

```bash
uv run benchmarks/simple_page.py
```

| Renderer | µs/page |
| :--- | ---: |
| htmlkit fresh | 2.84 |
| htmlkit reused | 1.18 |
| Jinja | 3.01 |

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
| htmlkit | 225.44 |
| htmlkit repeat | 61.05 |
| Jinja | 241.29 |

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
| 20 | 10 | 147 | 2.22 | 3.89 | 0.51 | 2.84 |
| 20 | 32 | 389 | 5.26 | 5.30 | 0.98 | 3.48 |
| 20 | 100 | 1,137 | 15.03 | 9.14 | 2.44 | 5.43 |
| 5,120 | 10 | 7,797 | 11.81 | 13.48 | 15.45 | 17.78 |
| 5,120 | 32 | 8,039 | 14.84 | 14.59 | 15.92 | 18.42 |
| 5,120 | 100 | 8,787 | 24.59 | 18.64 | 17.38 | 20.37 |

### Mixed tags

| Text chars | Depth | Output bytes | htmlkit (µs) | Jinja (µs) | htmlkit peak (KiB) | Jinja peak (KiB) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20 | 10 | 187 | 2.71 | 5.38 | 0.71 | 3.03 |
| 20 | 32 | 517 | 7.95 | 9.00 | 1.35 | 3.89 |
| 20 | 100 | 1,537 | 25.44 | 20.25 | 3.34 | 6.45 |
| 5,120 | 10 | 7,837 | 12.62 | 14.82 | 15.65 | 17.98 |
| 5,120 | 32 | 8,167 | 19.62 | 18.79 | 16.29 | 18.83 |
| 5,120 | 100 | 9,187 | 41.08 | 29.89 | 18.29 | 21.39 |

### Mixed tags with attributes

| Text chars | Depth | Output bytes | htmlkit (µs) | Jinja (µs) | htmlkit peak (KiB) | Jinja peak (KiB) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20 | 10 | 337 | 6.07 | 7.79 | 1.14 | 4.17 |
| 20 | 32 | 1,019 | 19.20 | 17.20 | 2.47 | 7.68 |
| 20 | 100 | 3,127 | 60.34 | 44.18 | 6.59 | 18.94 |
| 5,120 | 10 | 7,987 | 16.45 | 17.37 | 16.08 | 19.11 |
| 5,120 | 32 | 8,669 | 31.26 | 26.82 | 17.41 | 22.62 |
| 5,120 | 100 | 10,777 | 77.39 | 54.61 | 21.53 | 33.88 |

### Mixed tags with siblings

| Text chars | Depth | Output bytes | htmlkit (µs) | Jinja (µs) | htmlkit peak (KiB) | Jinja peak (KiB) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20 | 10 | 327 | 5.96 | 7.91 | 1.20 | 4.16 |
| 20 | 32 | 987 | 18.86 | 17.17 | 2.48 | 7.65 |
| 20 | 100 | 3,027 | 58.99 | 44.73 | 6.47 | 18.84 |
| 5,120 | 10 | 7,977 | 16.71 | 17.64 | 16.14 | 19.10 |
| 5,120 | 32 | 8,637 | 31.65 | 27.29 | 17.43 | 22.59 |
| 5,120 | 100 | 10,677 | 77.36 | 54.69 | 21.41 | 33.78 |

## Realistic page benchmark

```bash
uv run benchmarks/realistic_page.py
```

| Renderer | µs/page (12,083 bytes) |
| :--- | ---: |
| htmlkit fresh | 185.91 |
| htmlkit reused | 152.63 |
| htmlkit repeat | 62.39 |
| Jinja | 106.60 |

Builds a complete inventory page of about 12 KB: a head with charset, title, and stylesheet; a header with a five-link navigation list whose current link carries an `active` class and a heading; a main section with a 50-row, 6-column data table whose cells mix integers, escaped names, non-ASCII owners, a status class attribute, and an edit link with `&` in its URL; a form with ten label and input pairs using the boolean `required` attribute, a select with a conditionally `selected` option, a textarea, and a submit button; and a footer with a `time` element. The page has about 430 elements and 370 escaped values, so element construction dominates rather than any single long string.

The **htmlkit fresh** path builds every element with keyword attributes on each render. The **htmlkit reused** path prepares the static head, header, table head, footer, and attributed `html`, `table`, `td`, `form`, and `select` templates once, then builds the table body and form fields on each render. The **htmlkit repeat** path is the reused page with the table rows rendered from a `tr` template whose cells hold `each` placeholders, filled by one `repeat()` call. The **Jinja** path renders one compiled, autoescaped template with `for` loops and `if` conditions for the same context. Conditional attributes use `None` values in htmlkit, which omit the attribute, and `{% if %}` blocks in Jinja. All four outputs must equal independently assembled expected HTML before timing.

Results report the median time per page across five repeats of 1,000 pages, with input preparation, Jinja compilation, validation, and printing excluded. Every htmlkit element costs one Python call and one allocation, so pages with hundreds of small elements, such as table cells, are where a compiled template that emits static text in bulk has its largest advantage. Keyword attributes add to that: each attributed element normalizes its names through a cached lookup, renders the values, and allocates a new tag definition, which costs roughly three times as much as an element with only text. Preparing attributed elements once, as the reused path does with `td(class_="number")`, pays that cost outside the timed render. A bound template removes the per-element cost from the rows entirely: `repeat()` compiles the template's HTML into static pieces and slots for bound values the first time it is filled. Each batch copies the pieces once, then reuses the slots across rows. Each row calls its accessors, escapes the values, fills the slots, and joins the pieces, avoiding per-row format string parsing and argument expansion. The batch-local copy keeps recursive bindings from overwriting an outer row's content.

## Templates benchmark

```bash
uv run benchmarks/templates.py
```

| Scenario | µs/call |
| :--- | ---: |
| Build template only | 10.50 |
| Fill reused, 50 rows | 31.09 |
| Build + fill, 50 rows | 43.43 |
| Dynamic 10 columns | 54.56 |
| Nested lists | 13.60 |

Separates the costs of a `repeat()` template: building the element that holds the placeholders, compiling it, and filling it. The first three scenarios use the row template from the realistic page benchmark, a `tr` with six cells whose `each` placeholders appear as children, as a whole `href` attribute, and inside the text of a `class` attribute. It is filled from 50 named tuples whose names contain `&` and angle brackets.

- **Build template only** constructs the row element and its placeholders without filling it. Compilation is not included, because it happens the first time the template is filled.
- **Fill reused** fills a template built and compiled once outside the timing, as an application does with a module-level template.
- **Build + fill** builds, compiles, and fills the template on every call, as a function that creates its template inline does.
- **Dynamic 10 columns** builds a row from a list of ten `each[column]` placeholders with `td.repeat()`, then fills it from 50 tuples of ten strings. The template is built on every call.
- **Nested lists** fills an `li` template from ten groups, where a callback placeholder returns `li.repeat()` over each group's five items. The template is built on every call.

Filling the reused template costs about 0.6 µs per row. Building and compiling it adds about 12 µs, roughly the cost of filling 20 more rows, so a template built inline costs about 40% more than a reused one at 50 rows. Nearly all of that is building the elements; compiling the built template takes about 2 µs.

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
| 16 | 1.2 | 10.52 | 2.86 | 13.42 |
| 256 | 13.2 | 22.83 | 14.51 | 25.75 |
| 600 | 30.4 | 40.94 | 30.95 | 43.43 |

### Prose, occasional `&`

| Chars/paragraph | Output (KB) | htmlkit (µs) | htmlkit repeat (µs) | Jinja (µs) |
| ---: | ---: | ---: | ---: | ---: |
| 16 | 1.4 | 11.80 | 4.09 | 14.88 |
| 256 | 14.0 | 33.26 | 24.55 | 35.43 |
| 600 | 32.4 | 65.92 | 55.61 | 68.77 |

### All five specials

| Chars/paragraph | Output (KB) | htmlkit (µs) | htmlkit repeat (µs) | Jinja (µs) |
| ---: | ---: | ---: | ---: | ---: |
| 16 | 2.6 | 12.49 | 4.44 | 15.11 |
| 256 | 32.8 | 40.75 | 30.54 | 44.10 |
| 600 | 75.6 | 82.64 | 69.68 | 82.59 |

## Attributes benchmark

```bash
uv run benchmarks/attributes.py
```

| Variant | Attributes | Output (KB) | htmlkit (µs) | Jinja (µs) |
| :--- | ---: | ---: | ---: | ---: |
| No attributes | 0 | 2.6 | 23.76 | 28.80 |
| Six attributes | 6 | 17.0 | 123.08 | 102.81 |
| Six, three prepared | 6 | 17.0 | 106.77 | 103.57 |
| Mixed value types | 8 | 9.4 | 156.29 | 110.58 |
| Eight from dict | 8 | 21.8 | 150.02 | 539.80 |
| Eight from dict, cache full | 8 | 21.8 | 297.63 | 539.74 |

Renders 100 elements inside a `div`, varying only how their keyword attributes are passed, so the cost of attributes can be separated from the cost of elements:

- **No attributes** renders `a` elements with text only, as a baseline.
- **Six attributes** passes six string attributes to each `a` element, including a URL with `&` and a title with double quotes that need escaping.
- **Six, three prepared** produces the same output by adding `href`, `id`, and `title` to a prepared `a(class_="nav-link", rel="noopener", target="_blank")`.
- **Mixed value types** renders `input` elements with string, integer, float, `True`, `False`, and `None` values, so boolean attributes appear or disappear and `None` omits the attribute. Jinja uses `{% if %}` blocks for the same result.
- **Eight from dict** unpacks a dictionary of eight `data-*` attributes per element with `div(**attributes)`. Jinja uses its `xmlattr` filter, its usual way of rendering attributes from a dictionary.
- **Eight from dict, cache full** repeats that with attribute names of the same length that are first used after 2,000 other generated names. htmlkit caches the normalized name for each keyword it sees, up to a limit that bounds memory, so these names are validated with a regular expression on every call. This models an application that generates many distinct attribute names at runtime.

Every variant is checked against independently escaped expected HTML before timing. Results report the median time per render across five repeats of 1,000 renders, with input preparation, Jinja compilation, validation, and printing excluded.

Each string attribute adds about 0.17 µs per element, which is why Jinja, writing static attribute text in bulk, is faster once elements carry several attributes. Adding attributes to a prepared element is about 13% faster than passing them all: the inherited attributes are already rendered in the prepared opening tag, so htmlkit renders only the new ones after them. A new attribute that overrides an inherited one keeps the inherited attribute's position, so that call renders the whole set again and saves nothing. Unpacking a dictionary is about 3.6 times faster than Jinja's `xmlattr` filter, which validates every key on each render. Once the name cache is full, new names take twice as long, but remain faster than `xmlattr`.

## Syntax benchmark

```bash
uv run benchmarks/syntax.py
```

| Variant | Keywords (µs) | Chained call (µs) | Subscript (µs) |
| :--- | ---: | ---: | ---: |
| Text, two attributes | 59.60 | 75.82 | 76.72 |
| Three elements, two attributes | 73.53 | 89.54 | 93.94 |
| Text, no attributes | 24.12 | 41.60 | 24.90 |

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

Writing attributes first costs about 0.16 µs more per element with either a second call or square brackets, because the first call builds an element with no children before the second step adds them. Square brackets take about as long as a second call for one child and about 5% longer for three, which arrive as a tuple that is unpacked into a call. Without attributes, square brackets on a bare tag cost about the same as a call, and the empty call in `p()(text)` adds a similar 0.17 µs. Preparing the attributes once and reusing the element, as in the attributes benchmark, avoids the extra cost in both forms.

## Scaling benchmark

```bash
uv run benchmarks/scaling.py
```

### Table row time

| Rows | Output (KB) | htmlkit (µs/row) | htmlkit repeat (µs/row) | Jinja (µs/row) |
| ---: | ---: | ---: | ---: | ---: |
| 10 | 1.4 | 1.806 | 0.598 | 1.236 |
| 100 | 14.1 | 1.774 | 0.516 | 1.026 |
| 1,000 | 144.6 | 1.749 | 0.515 | 0.974 |
| 10,000 | 1,485.6 | 1.812 | 0.530 | 1.015 |

### Table row memory

| Rows | htmlkit peak (KiB) | htmlkit repeat peak (KiB) | Jinja peak (KiB) |
| ---: | ---: | ---: | ---: |
| 10 | 4.1 | 3.5 | 8.3 |
| 100 | 39.6 | 32.6 | 62.9 |
| 1,000 | 402.2 | 331.3 | 612.5 |
| 10,000 | 4,093.3 | 3,385.3 | 6,225.1 |

### Tree shape time

| Branching | Depth | Elements | Output (KB) | htmlkit (µs) | Jinja (µs) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 4,096 | 1 | 4,097 | 122.9 | 973.45 | 1,418.34 |
| 64 | 2 | 4,161 | 123.6 | 1,052.42 | 1,582.33 |
| 16 | 3 | 4,369 | 125.9 | 1,152.34 | 1,872.60 |
| 8 | 4 | 4,681 | 129.3 | 1,342.28 | 2,307.97 |
| 4 | 6 | 5,461 | 137.9 | 1,624.19 | 3,433.16 |
| 2 | 12 | 8,191 | 167.9 | 2,898.03 | 7,307.53 |

### Tree shape memory

| Branching | Depth | htmlkit peak (KiB) | Jinja peak (KiB) |
| ---: | ---: | ---: | ---: |
| 4,096 | 1 | 724.6 | 767.2 |
| 64 | 2 | 249.2 | 371.6 |
| 16 | 3 | 248.0 | 373.8 |
| 8 | 4 | 253.7 | 383.1 |
| 4 | 6 | 270.0 | 407.9 |
| 2 | 12 | 328.5 | 495.9 |

The other benchmarks render one fixed size. This one checks how cost grows with the size and shape of a document, where a renderer that copies or retains more than it needs would show a rising cost per row or a peak memory out of proportion to the output.

The **table rows** sweep renders a table of 10 to 10,000 rows, each with an integer, an escaped name, an email address, and an edit link whose URL contains `&`. The **htmlkit** path builds every row and cell element, **htmlkit repeat** fills a `tr` template prepared once, and **Jinja** renders a compiled template with a `for` loop. Each repeat renders 100,000 rows in total, as 10,000 tables of 10 rows down to 10 tables of 10,000 rows, and the table reports the median time per row.

The **tree shapes** sweep renders trees of 4,096 escaped `p` leaves, from a single `div` holding all of them to a binary tree 12 levels deep. Inner nodes are `div` elements. htmlkit renders the tree with a recursive function, as an application does with components that call child components, and Jinja uses a recursive `for` loop. The table reports the median time per tree across five repeats of 20 renders.

Peak memory is measured as in the deep nesting benchmark: the median of five single renders, each in a fresh `tracemalloc` session, with the final string still alive. Every case is checked against independently assembled expected HTML before timing, and inputs, Jinja compilation, and validation are excluded.

All three renderers scale linearly with table length: time per row stays flat from 10 to 10,000 rows, and peak memory grows in proportion to the output, at about 2.8 times the output size for htmlkit and 4.3 times for Jinja. For trees, each element stores its rendered HTML, so a parent copies its children's HTML when it is built, and a leaf's HTML is copied once per level above it. Going from one level to twelve doubles the element count and triples htmlkit's time, while Jinja's recursive loop, which also renders each level into an intermediate string, slows down more than fivefold. The single wide level has the highest peak memory for both renderers, because all 4,096 leaves are alive in one list before their parent joins them.
