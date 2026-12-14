"""Build placeholders and track their positions in HTML templates."""

from collections.abc import Callable
from itertools import count
from operator import attrgetter, itemgetter
from typing import Any, Self
from weakref import WeakValueDictionary

from markupsafe import _escape_inner as _escape

_NEWLINES = ("\n", "\r")

type _Getter = Callable[[Any], object]

# A placeholder renders as a NUL-delimited marker, but templates never search text for
# markers: each bound string records the span of every placeholder it contains, so text
# that merely looks like a marker stays text. Marker IDs are never reused, and the
# accessor caches are weak: placeholder strings and templates own the bindings.
_BINDING_IDS = count()
_ATTRIBUTES: WeakValueDictionary[str, _Binding] = WeakValueDictionary()
# Cache by identity so an arbitrary key cannot root its own template through this
# registry. The live binding's itemgetter keeps the key (and its identity) alive.
_KEYS: WeakValueDictionary[int, _Binding] = WeakValueDictionary()
# A slot is ``(start, end, binding, name)``, the span of a placeholder in its string. A
# name of None marks content, "" a value interpolated into attribute text, and any other
# name a whole `` name="..."`` attribute that a value can drop or flag.
type _Slot = tuple[int, int, _Binding, str | None]
type Template = tuple[list[str], list[tuple[int, _Getter]], list[tuple[int, str | None, _Getter]]]


class _Binding:
    """An accessor owned by the strings containing its marker."""

    __slots__ = ("__weakref__", "get", "marker")

    def __init__(self, getter: _Getter) -> None:
        self.get = getter
        index = str(next(_BINDING_IDS))
        self.marker = f"\x00{index}\x00"


_ITEM = _Binding(lambda item: item)


def shift(slots: tuple[_Slot, ...], offset: int) -> tuple[_Slot, ...]:
    """Move slots right by ``offset`` characters."""
    if len(slots) == 1:
        # Most bound strings hold one placeholder; skip the generator for them.
        start, end, binding, name = slots[0]
        return ((start + offset, end + offset, binding, name),)
    return tuple(
        (start + offset, end + offset, binding, name) for start, end, binding, name in slots
    )


class BoundString(str):
    """String content that owns its placeholder slots and its compiled template."""

    __slots__ = ("slots", "template")
    slots: tuple[_Slot, ...]
    template: Template | None

    def __new__(cls, html: str, slots: tuple[_Slot, ...]) -> Self:
        value = super().__new__(cls, html)
        value.slots = slots
        value.template = None
        return value

    def __str__(self) -> str:
        return self

    def __add__(self, other: str) -> str:
        slots = self.slots
        if type(other) is BoundString:
            slots += shift(other.slots, len(self))
        return BoundString(str.__add__(self, other), slots)

    def __radd__(self, other: str) -> str:
        return BoundString(str.__add__(other, self), shift(self.slots, len(other)))

    def __copy__(self) -> Self:
        """Share immutable text and its binding ownership when copied."""
        return self

    def __deepcopy__(self, memo: dict[int, Any]) -> Self:
        # Like ordinary strings, copies share content. In particular, do not clone
        # a callback's captured state or an instance owning a bound method.
        return self


def join(parts: list[str], separator: str = "") -> str:
    """Join pieces, moving each placeholder slot to its place in the result."""
    html = separator.join(parts)
    slots: list[_Slot] = []
    offset = 0
    step = len(separator)
    for part in parts:
        if type(part) is BoundString:
            owned = part.slots
            if len(owned) == 1:
                start, end, binding, name = owned[0]
                slots.append((start + offset, end + offset, binding, name))
            else:
                slots.extend(shift(owned, offset))
        offset += len(part) + step
    return BoundString(html, tuple(slots)) if slots else html


def keep_newline(html: str, at: int) -> str:
    """Insert a newline at ``at`` when the content there starts with one.

    Parsers drop one newline at the start of ``pre`` and ``textarea`` content, so a
    leading newline or carriage return needs a newline in front of it. A placeholder
    at ``at`` may fill one in later, so it always gets one; parsers drop it if it is
    not needed.
    """
    if type(html) is not BoundString:
        return f"{html[:at]}\n{html[at:]}" if html.startswith(_NEWLINES, at) else html
    slots = html.slots
    if not html.startswith(_NEWLINES, at) and not any(slot[0] == at for slot in slots):
        return html
    return BoundString(
        f"{html[:at]}\n{html[at:]}",
        tuple(
            (start + 1, end + 1, b, n) if start >= at else (start, end, b, n)
            for start, end, b, n in slots
        ),
    )


def _placeholder(binding: _Binding) -> BoundString:
    """Return a string holding only the marker of ``binding``."""
    marker = binding.marker
    return BoundString(marker, ((0, len(marker), binding, None),))


def escape_bound(text: BoundString) -> BoundString:
    """Escape the text around placeholders, keeping each placeholder as content."""
    slots = text.slots
    if len(slots) == 1:
        start, end, binding, name = slots[0]
        if name is None:
            if not start and end == len(text):
                # A bare placeholder is only its marker, which has nothing to escape.
                return text
            before = _escape(text[:start])
            offset = len(before)
            return BoundString(
                before + binding.marker + _escape(text[end:]),
                ((offset, offset + end - start, binding, None),),
            )
    pieces: list[str] = []
    escaped: list[_Slot] = []
    offset = position = 0
    for start, end, binding, name in slots:
        if name:
            # Narrow a whole attribute to its marker, which ends before the closing quote.
            end -= 1
            start = end - len(binding.marker)
        static = _escape(text[position:start])
        pieces.append(static)
        pieces.append(binding.marker)
        offset += len(static)
        escaped.append((offset, offset + end - start, binding, None))
        offset += end - start
        position = end
    pieces.append(_escape(text[position:]))
    return BoundString("".join(pieces), tuple(escaped))


def bound_attribute(name: str | None, value: BoundString) -> BoundString:
    """Escape an attribute and position its slots for a later repeat().

    A lone placeholder owns the whole named attribute so it can omit or flag it.
    In interpolated text, even a lone placeholder can only fill the text.
    """
    value = escape_bound(value)
    slots = value.slots
    if name is None:
        html = value
        offset = 0
    else:
        prefix = f' {name}="'
        html = f'{prefix}{value}"'
        if len(slots) == 1 and slots[0][0] == 0 and slots[0][1] == len(value):
            return BoundString(html, ((0, len(html), slots[0][2], name),))
        offset = len(prefix)
    return BoundString(
        html,
        tuple((start + offset, end + offset, binding, "") for start, end, binding, _ in slots),
    )


def bind(accessor: str | _Getter | None = None, /) -> str:
    """Return a placeholder that ``repeat()`` fills from each item.

    A string accessor reads an attribute of the item, including dotted paths, a
    callable receives the item and returns the value, and no accessor uses the
    item itself. The placeholder is a string, so it works as a child, as an
    attribute value, or inside a longer string built with ``+``. Keep this string
    or its template alive to retain the accessor. ``each`` offers the same
    placeholders through attribute and item access.
    """
    if accessor is None:
        return _placeholder(_ITEM)
    if type(accessor) is str:
        binding = _ATTRIBUTES.get(accessor)
        if binding is None:
            binding = _ATTRIBUTES[accessor] = _Binding(attrgetter(accessor))
        return _placeholder(binding)
    if callable(accessor):
        return _placeholder(_Binding(accessor))
    raise TypeError(f"Unsupported binding accessor: {type(accessor).__name__}")


class _Each:
    """The item being rendered by ``repeat()``, expressed through placeholders.

    ``each.name`` reads an attribute of the item, ``each[key]`` indexes it,
    ``each(accessor)`` is ``bind(accessor)``, and ``each`` by itself is the item.
    """

    __slots__ = ()

    def __getattr__(self, name: str) -> str:
        if name.startswith("__"):
            raise AttributeError(f"'each' object has no attribute {name!r}")
        return bind(name)

    def __getitem__(self, key: object) -> str:
        binding = _KEYS.get(id(key))
        if binding is None:
            binding = _KEYS[id(key)] = _Binding(itemgetter(key))
        return _placeholder(binding)

    def __call__(self, accessor: str | _Getter, /) -> str:
        return bind(accessor)

    def __html__(self) -> str:
        return _placeholder(_ITEM)

    def __repr__(self) -> str:
        return "each"


each = _Each()


def compile_template(html: BoundString) -> Template:
    """Split template HTML into static pieces and slots for bound values.

    Content and attribute getters retain their separate evaluation order.
    An attribute slot with no name interpolates a value into static attribute text.
    """
    parts = [""]
    contents: list[tuple[int, _Getter]] = []
    attributes: list[tuple[int, str | None, _Getter]] = []
    position = 0
    for start, end, binding, name in html.slots:
        parts[-1] += html[position:start]
        if name is None:
            contents.append((len(parts), binding.get))
        else:
            attributes.append((len(parts), name or None, binding.get))
        parts.extend(("", ""))
        position = end
    parts[-1] += html[position:]
    return parts, contents, attributes
