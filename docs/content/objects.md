# Rendered objects

`Element`, `Fragment`, and `Raw` objects are immutable. Each one holds HTML that was rendered when it was created, which is why they can be compared, hashed, copied, pickled, and encoded like values.

## Snapshots

Children are rendered when the element is built. Changing a list afterwards does not change the element, and an existing element cannot be modified; calling it returns a new one:

```python
from htmlkit import li, ul

rows = [li("First"), li("Second")]
menu = ul(rows)
rows.clear()

str(menu)
# '<ul><li>First</li><li>Second</li></ul>'
```

Because nothing can change them, elements built once at import time can be reused in every page or response.

## Bytes

`encode()` returns the rendered HTML as bytes. It takes the same encoding and errors arguments as `str.encode()` and uses UTF-8 by default:

```python
from pathlib import Path

from htmlkit import p

page = p("café")

page.encode()
# b'<p>caf\xc3\xa9</p>'

page.encode("ascii", errors="xmlcharrefreplace")
# b'<p>caf&#233;</p>'

Path("page.html").write_bytes(page.encode())
```

This method is also what lets FastAPI and Starlette accept an element directly, as in `HTMLResponse(page)`.

## Equality and hashing

Two objects are equal when they have the same type and the same rendered HTML, however they were built. An element never equals a plain string, a fragment, or `Raw` with the same HTML:

```python
from htmlkit import Element, Fragment, Raw, p

p("A", id="x") == Element("p", "A", id="x")
# True

p("A") == "<p>A</p>"
# False

p("A") == Fragment(p("A"))
# False

len({p("A"), p("A"), Fragment(p("A")), Raw("<p>A</p>")})
# 3
```

Equal objects have equal hashes, so they work as dictionary keys, in sets, and as arguments to cached functions such as those wrapped with `functools.lru_cache`. In tests, compare against another element, or compare `str(element)` with the expected HTML.

The `repr()` shows the type and its HTML, for example `Element('<p>A &amp; B</p>')`.

## Not strings

These objects are not strings. They have no length, cannot be sliced, and cannot be joined with `+`; call `str()` first for string operations, and group them with `Fragment` instead of concatenating. They are always true in a condition, including an empty `Fragment`, so compare `str(fragment)` with `""` to test for no content.

## Copying and pickling

`copy.copy()`, `copy.deepcopy()`, and `pickle` all preserve the type and the rendered HTML without escaping it again. A restored element keeps its tag and attributes, so it can still be called to make updated elements. This allows rendered components to be stored in a cache or sent between processes:

```python
import pickle

from htmlkit import p

note = p("A & B", class_="note")
restored = pickle.loads(pickle.dumps(note))

restored == note
# True

str(restored("C", id="next"))
# '<p class="note" id="next">C</p>'
```

As with any pickle, only load data from a source you trust. A pickled `Raw`, `Fragment`, or `Element` is inserted as trusted HTML when it is loaded.
