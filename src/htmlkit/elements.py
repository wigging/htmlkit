"""HTML element construction, attribute validation, and rendering."""

import re
from collections.abc import Callable, Iterable, Mapping
from enum import Enum
from functools import lru_cache
from itertools import count
from operator import attrgetter, itemgetter
from typing import Any, Protocol, Self
from weakref import WeakValueDictionary

# markupsafe's C escaper visits every character once and returns the same object when
# nothing needs escaping. Calling it directly costs less than any Python wrapper, and a
# single pass never degrades on text dense with special characters.
from markupsafe import _escape_inner as _escape


class SupportsHtml(Protocol):
    """Objects that expose already escaped HTML through ``__html__()``."""

    def __html__(self) -> str:
        """Return HTML that can be inserted without further escaping."""
        ...


type Child = str | int | SupportsHtml | None | list[Child] | tuple[Child, ...]
type Attribute = str | int | float | bool | None

_ATTRIBUTE_NAME = re.compile(r"[A-Za-z_:@][A-Za-z0-9_.:-]*")
_TAG_NAME = re.compile(r"[a-z][a-z0-9-]*")
_VOID_TAGS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)
# HTML parsers drop one newline right after these opening tags. They read a carriage
# return as a newline too, whether or not a line feed follows it.
_NEWLINE_TAGS = frozenset({"listing", "pre", "textarea"})
_NEWLINES = ("\n", "\r")
_new = object.__new__

# Keyword argument names are almost always literals, so map each one seen to its
# normalized, validated attribute name. A dict lookup beats an lru_cache call, and the
# size cap bounds memory when names are generated at runtime.
_ATTRIBUTE_NAMES: dict[str, str] = {}
_ATTRIBUTE_NAME_LIMIT = 1024


class _Missing(Enum):
    CHILD = 0


_MISSING = _Missing.CHILD


def _attribute_name(keyword: str) -> str:
    """Normalize a keyword into an attribute name, validating and caching it."""
    # A lone underscore is the hyperscript attribute, so it is kept as written.
    name = keyword if keyword == "_" else keyword.removesuffix("_").replace("_", "-")
    if not _ATTRIBUTE_NAME.fullmatch(name):
        raise ValueError(f"Invalid HTML attribute name: {name!r}")
    name = name.lower()
    if len(_ATTRIBUTE_NAMES) < _ATTRIBUTE_NAME_LIMIT:
        _ATTRIBUTE_NAMES[keyword] = name
    return name


def _duplicate(attributes: Mapping[str, Attribute]) -> None:
    """Raise for the first pair of keywords that normalize to the same attribute name."""
    seen: set[str] = set()
    for keyword in attributes:
        name = _attribute_name(keyword)
        if name in seen:
            raise TypeError(f"Duplicate HTML attribute: {name!r}")
        seen.add(name)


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
type _Template = tuple[list[str], list[tuple[int, _Getter]], list[tuple[int, str | None, _Getter]]]


class _Binding:
    """An accessor owned by the strings containing its marker."""

    __slots__ = ("__weakref__", "get", "marker")

    def __init__(self, getter: _Getter) -> None:
        self.get = getter
        index = str(next(_BINDING_IDS))
        self.marker = f"\x00{index}\x00"


_ITEM = _Binding(lambda item: item)


def _shift(slots: tuple[_Slot, ...], offset: int) -> tuple[_Slot, ...]:
    """Move slots right by ``offset`` characters."""
    if len(slots) == 1:
        # Most bound strings hold one placeholder; skip the generator for them.
        start, end, binding, name = slots[0]
        return ((start + offset, end + offset, binding, name),)
    return tuple(
        (start + offset, end + offset, binding, name) for start, end, binding, name in slots
    )


class _BoundString(str):
    """String content that owns its placeholder slots and its compiled template."""

    __slots__ = ("_slots", "_template")
    _slots: tuple[_Slot, ...]
    _template: _Template | None

    def __new__(cls, html: str, slots: tuple[_Slot, ...]) -> Self:
        value = super().__new__(cls, html)
        value._slots = slots
        value._template = None
        return value

    def __str__(self) -> str:
        return self

    def __add__(self, other: str) -> str:
        slots = self._slots
        if type(other) is _BoundString:
            slots += _shift(other._slots, len(self))
        return _BoundString(str.__add__(self, other), slots)

    def __radd__(self, other: str) -> str:
        return _BoundString(str.__add__(other, self), _shift(self._slots, len(other)))

    def __copy__(self) -> Self:
        """Share immutable text and its binding ownership when copied."""
        return self

    def __deepcopy__(self, memo: dict[int, Any]) -> Self:
        # Like ordinary strings, copies share content. In particular, do not clone
        # a callback's captured state or an instance owning a bound method.
        return self


def _join(parts: list[str], separator: str = "") -> str:
    """Join pieces, moving each placeholder slot to its place in the result."""
    html = separator.join(parts)
    slots: list[_Slot] = []
    offset = 0
    step = len(separator)
    for part in parts:
        if type(part) is _BoundString:
            owned = part._slots
            if len(owned) == 1:
                start, end, binding, name = owned[0]
                slots.append((start + offset, end + offset, binding, name))
            else:
                slots.extend(_shift(owned, offset))
        offset += len(part) + step
    return _BoundString(html, tuple(slots)) if slots else html


def _keep_newline(html: str, at: int) -> str:
    """Insert a newline at ``at`` when the content there starts with one.

    Parsers drop one newline at the start of ``pre`` and ``textarea`` content, so a
    leading newline or carriage return needs a newline in front of it. A placeholder
    at ``at`` may fill one in later, so it always gets one; parsers drop it if it is
    not needed.
    """
    if type(html) is not _BoundString:
        return f"{html[:at]}\n{html[at:]}" if html.startswith(_NEWLINES, at) else html
    slots = html._slots
    if not html.startswith(_NEWLINES, at) and not any(slot[0] == at for slot in slots):
        return html
    return _BoundString(
        f"{html[:at]}\n{html[at:]}",
        tuple(
            (start + 1, end + 1, b, n) if start >= at else (start, end, b, n)
            for start, end, b, n in slots
        ),
    )


def _placeholder(binding: _Binding) -> _BoundString:
    """Return a string holding only the marker of ``binding``."""
    marker = binding.marker
    return _BoundString(marker, ((0, len(marker), binding, None),))


def _escape_bound(text: _BoundString) -> _BoundString:
    """Escape the text around placeholders, keeping each placeholder as content."""
    slots = text._slots
    if len(slots) == 1:
        start, end, binding, name = slots[0]
        if name is None:
            if not start and end == len(text):
                # A bare placeholder is only its marker, which has nothing to escape.
                return text
            before = _escape(text[:start])
            offset = len(before)
            return _BoundString(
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
    return _BoundString("".join(pieces), tuple(escaped))


def _attribute_slots(value: _BoundString, name: str | None, offset: int) -> tuple[_Slot, ...]:
    """Return slots for an escaped value placed ``offset`` characters into its attribute.

    A named attribute whose value is exactly one placeholder becomes a whole attribute
    slot starting at 0, so the filled value follows the rules for None, False, and True.
    """
    slots = value._slots
    if name and len(slots) == 1 and slots[0][0] == 0 and slots[0][1] == len(value):
        return ((0, offset + len(value) + 1, slots[0][2], name),)
    return tuple((start + offset, end + offset, binding, "") for start, end, binding, _ in slots)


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


def _template(html: _BoundString) -> _Template:
    """Split template HTML into static pieces and slots for bound values.

    Content and attribute getters retain their separate evaluation order.
    An attribute slot with no name interpolates a value into static attribute text.
    """
    parts = [""]
    contents: list[tuple[int, _Getter]] = []
    attributes: list[tuple[int, str | None, _Getter]] = []
    position = 0
    for start, end, binding, name in html._slots:
        parts[-1] += html[position:start]
        if name is None:
            contents.append((len(parts), binding.get))
        else:
            attributes.append((len(parts), name or None, binding.get))
        parts.extend(("", ""))
        position = end
    parts[-1] += html[position:]
    return parts, contents, attributes


def _fill(template: _Template, items: Iterable[object]) -> Fragment:
    """Render a compiled template once per item in a single pass."""
    parts, contents, attributes = template
    # Reuse slots across rows, but never mutate the cached template: a callback may
    # fill the same template recursively while this render is still in progress.
    parts = parts.copy()
    rendered: list[str] = []
    escape = _escape
    child = _render_child
    # Plain text and integers convert as soon as their getter returns, which nothing
    # can observe. Any other value waits until every content getter has run, so
    # conversions with side effects keep their place after the getters.
    waiting: list[tuple[int, object]] = []
    bound_rows = False
    for item in items:
        bound = False
        for slot, get in contents:
            value = get(item)
            if type(value) is str:
                parts[slot] = escape(value)
            elif type(value) is int:
                parts[slot] = str(value)
            else:
                waiting.append((slot, value))
        if waiting:
            for slot, value in waiting:
                parts[slot] = content = child(value)
                if type(content) is _BoundString:
                    bound = True
            waiting.clear()
        for slot, name, get in attributes:
            attribute = get(item)
            if type(attribute) is str:
                content = escape(attribute)
            elif attribute is None or (attribute is False and name is not None):
                parts[slot] = content = ""
                continue
            elif attribute is True and name is not None:
                parts[slot] = content = f" {name}"
                continue
            elif isinstance(attribute, (str, int, float)):
                content = str(attribute)
                if type(content) is _BoundString:
                    # A placeholder value makes this row a template of its own.
                    content = _escape_bound(content)
                    if name is None:
                        content = _BoundString(content, _attribute_slots(content, None, 0))
                    else:
                        prefix = f' {name}="'
                        content = _BoundString(
                            f'{prefix}{content}"',
                            _attribute_slots(content, name, len(prefix)),
                        )
                    bound = True
                    del attribute
                    parts[slot] = content
                    continue
                content = escape(content)
            else:
                raise TypeError(f"Unsupported HTML attribute value: {type(attribute).__name__}")
            if name is not None:
                content = f' {name}="{content}"'
            # Do not retain converted attribute values during the next getter.
            del attribute
            parts[slot] = content
        if bound:
            rendered.append(_join(parts))
            bound_rows = True
        else:
            rendered.append("".join(parts))
    return Fragment._from_rendered(_join(rendered) if bound_rows else "".join(rendered))


def _render_all(children: Iterable[object]) -> tuple[list[str], bool]:
    """Render children and flag bound pieces without scanning their text."""
    parts = [
        child._html
        if type(child) is Element
        else _escape(child)
        if type(child) is str
        else _render_child(child)
        for child in children
    ]
    for part in parts:
        if type(part) is _BoundString:
            return parts, True
    return parts, False


def _render_child(child: object) -> str:
    if type(child) is Element:
        return child._html
    if type(child) is str:
        return _escape(child)
    if isinstance(child, _BoundString):
        return _escape_bound(child)
    if child is None:
        return ""
    if type(child) is int:
        return str(child)
    if child is False or child is True:
        # Render nothing, so ``condition and child`` can omit a child.
        return ""
    if isinstance(child, (list, tuple)):
        parts, bound = _render_all(child)
        return _join(parts) if bound else "".join(parts)
    if isinstance(child, _Markup):
        return child._html
    html = getattr(child, "__html__", None)
    if html is not None:
        return str(html())
    if isinstance(child, (str, int)):
        return _render_child(str(child))
    if isinstance(child, Mapping):
        raise TypeError("Pass attributes as keywords, not dictionaries")
    raise TypeError(f"Unsupported HTML child: {type(child).__name__}")


class _Markup:
    """Base for immutable objects that hold already rendered HTML."""

    __slots__ = ("_html",)
    _html: str

    def __str__(self) -> str:
        return self._html

    def __html__(self) -> str:
        return self._html

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self._html!r})"

    def __eq__(self, other: object) -> bool:
        if type(other) is not type(self):
            return NotImplemented
        return other._html == self._html

    def __hash__(self) -> int:
        return hash((type(self), self._html))

    def encode(self, encoding: str = "utf-8", errors: str = "strict") -> bytes:
        """Encode rendered HTML, using UTF-8 by default."""
        return self._html.encode(encoding, errors)


class Raw(_Markup):
    """Trusted HTML inserted without escaping.

    Use only for markup the application controls, such as inline scripts and
    styles. The content is never validated or sanitized.
    """

    __slots__ = ()

    def __new__(cls, html: str, /) -> Self:
        """Wrap a trusted string without validating or escaping its content."""
        if not isinstance(html, str):
            raise TypeError("Raw HTML must be a string")
        raw = _new(cls)
        raw._html = html
        return raw

    def __reduce__(self) -> tuple[type[Self], tuple[str]]:
        """Return reconstruction data preserving the trusted HTML."""
        return type(self), (self._html,)


class Fragment(_Markup):
    """An immutable group of escaped children without a wrapping tag."""

    __slots__ = ()

    def __new__(cls, *children: Child) -> Self:
        """Snapshot children as escaped HTML without a wrapping tag."""
        return cls.from_iterable(children)

    @classmethod
    def from_iterable(cls, children: Iterable[Child], /) -> Self:
        """Immediately consume children and snapshot their escaped HTML."""
        parts, bound = _render_all(children)
        return cls._from_rendered(_join(parts) if bound else "".join(parts))

    @classmethod
    def _from_rendered(cls, rendered: str) -> Self:
        """Construct from already escaped HTML."""
        fragment = _new(cls)
        fragment._html = rendered
        return fragment

    def __reduce__(self) -> tuple[Callable[[str], Self], tuple[str]]:
        """Return reconstruction data that avoids escaping the fragment again."""
        return type(self)._from_rendered, (self._html,)


def comment(text: str, /) -> Fragment:
    """Return an HTML comment that is visible in the page source.

    Every ``--`` is removed from the text so it cannot end the comment early.
    """
    if not isinstance(text, str):
        raise TypeError("Comment text must be a string")
    return Fragment._from_rendered(f"<!-- {text.replace('--', '')} -->")


# A tag definition is the tuple ``(name, attributes, opening, closing, plain)``: the
# validated tag name, its normalized attributes, the opening tag without its final ``>``
# so that rendering can append the content in one string build, the closing tag, which
# is empty for void elements, and whether children can be wrapped as they are. That flag
# is false for void elements, for tags that drop a leading newline, and for an opening
# tag holding placeholders, so one test keeps all three off the common paths. A plain
# tuple builds and unpacks faster than any class, and the attributes dict is shared
# between elements and never mutated after creation.
type _Tag = tuple[str, dict[str, Attribute], str, str, bool]


def _opening(tag: str) -> str:
    """Return the start of an opening tag, prefixing the document element's doctype."""
    return "<!doctype html><html" if tag == "html" else f"<{tag}"


@lru_cache(maxsize=256)
def _definition(tag: str) -> _Tag:
    """Validate a tag name and build its attribute-free definition."""
    if not _TAG_NAME.fullmatch(tag):
        raise ValueError(f"Invalid HTML tag name: {tag!r}")
    closing = "" if tag in _VOID_TAGS else f"</{tag}>"
    return tag, {}, _opening(tag), closing, bool(closing) and tag not in _NEWLINE_TAGS


def _element[E: Element](cls: type[E], tag: _Tag, html: str) -> E:
    """Construct an element from its definition and fully rendered HTML."""
    if len(tag) == 4:
        # Elements pickled before definitions recorded the plain flag lack it.
        name, _, opening, closing = tag
        tag = (*tag, bool(closing) and name not in _NEWLINE_TAGS and type(opening) is str)
    element = _new(cls)
    element._tag = tag
    element._html = html
    element._count = 0
    return element


class Element(_Markup):
    """An immutable HTML element built from a tag, children, and keyword attributes."""

    # Share the tag definition between calls. Most elements store fully rendered HTML.
    # Wrapping a single element in a run of identical tags, or wrapping such a run,
    # stores the child and a run count instead, so deep nesting avoids copying the
    # child's HTML at every level; the rendered HTML is materialized by __getattr__
    # the first time it is read.
    __slots__ = ("_count", "_inner", "_tag")
    _tag: _Tag
    _inner: str | Element
    _count: int

    def __getattr__(self, name: str) -> str:
        """Materialize and cache the rendered HTML of an element that wraps a chain."""
        if name != "_html":
            raise AttributeError(f"{type(self).__name__!r} object has no attribute {name!r}")
        node: str | Element = self._inner
        if isinstance(node, str):
            _, _, opening, closing, _ = self._tag
            count = self._count
            prefix = f"{opening}>" * count
            html = f"{prefix}{node}{closing * count}"
            if type(node) is _BoundString:
                html = _BoundString(html, _shift(node._slots, len(prefix)))
            self._html = html
            return html
        openings: list[str] = []
        closings: list[str] = []
        node = self
        while not isinstance(node, str):
            _, _, opening, closing, _ = node._tag
            count = node._count
            openings.append(f"{opening}>" * count)
            closings.append(closing * count)
            node = node._inner
        closings.reverse()
        prefix = "".join(openings)
        html = f"{prefix}{node}{''.join(closings)}"
        if type(node) is _BoundString:
            html = _BoundString(html, _shift(node._slots, len(prefix)))
        self._html = html
        return html

    def __new__(
        cls,
        tag: str,
        /,
        *children: Child,
        **attributes: Attribute,
    ) -> Self:
        """Build an element from a tag, children, and keyword attributes."""
        if not isinstance(tag, str):
            raise TypeError("HTML tag name must be a string")
        definition = _definition(tag)
        _, _, opening, closing, _ = definition
        element = _element(cls, definition, f"{opening}>{closing}")
        if not children and not attributes:
            return element
        return element.__call__(*children, **attributes)

    def __call__(
        self,
        first: Child | _Missing = _MISSING,
        /,
        *children: Child,
        **attributes: Attribute,
    ) -> Self:
        """Replace children and merge keyword attributes.

        Attribute names lose one trailing underscore and replace remaining
        underscores with hyphens, such as ``class_`` and ``aria_label``, then
        become lowercase.
        """
        definition = self._tag
        tag, base, opening, closing, plain = definition
        if attributes:
            names = _ATTRIBUTE_NAMES
            merged: dict[str, Attribute] = {}
            slots: list[_Slot] | None = None
            if base:
                # Normalize the new keywords first. New names follow the inherited ones,
                # so only they are rendered onto the inherited opening tag. A name that
                # overrides an inherited entry keeps its place, so the whole set is
                # rendered again from the bare tag.
                for keyword, value in attributes.items():
                    merged[names.get(keyword) or _attribute_name(keyword)] = value
                if len(merged) != len(attributes):
                    _duplicate(attributes)
                attributes = merged
                merged = base | merged
                if len(merged) == len(base) + len(attributes):
                    if type(opening) is _BoundString:
                        # Appending keeps the inherited placeholder offsets.
                        slots = list(opening._slots)
                else:
                    attributes = merged
                    opening = _opening(tag)
            # Inherited names are already normalized. Fresh attributes are normalized
            # while growing the opening tag, avoiding a separate pass. Reading each
            # value by its key costs less than building the pairs of ``items()``.
            for keyword in attributes:
                value = attributes[keyword]
                if base:
                    name = keyword
                else:
                    name = names.get(keyword) or _attribute_name(keyword)
                    merged[name] = value
                if type(value) is str:
                    opening = f'{opening} {name}="{_escape(value)}"'
                elif value is None or value is False:
                    continue
                elif value is True:
                    opening = f"{opening} {name}"
                elif type(value) is int or type(value) is float:
                    # Plain numbers never contain a character that needs escaping.
                    opening = f'{opening} {name}="{value}"'
                elif isinstance(value, (str, int, float)):
                    text = str(value)
                    if type(text) is _BoundString:
                        text = _escape_bound(text)
                        prefix = f' {name}="'
                        if slots is None:
                            slots = []
                        slots.extend(
                            _shift(_attribute_slots(text, name, len(prefix)), len(opening))
                        )
                        opening = f'{opening}{prefix}{text}"'
                    else:
                        opening = f'{opening} {name}="{_escape(text)}"'
                else:
                    raise TypeError(f"Unsupported HTML attribute value: {type(value).__name__}")
            if not base and len(merged) != len(attributes):
                _duplicate(attributes)
            if slots:
                opening = _BoundString(opening, tuple(slots))
                plain = False
            definition = (tag, merged, opening, closing, plain)
        elif not children:
            if plain:
                if type(first) is str:
                    element = _new(type(self))
                    element._tag = definition
                    element._html = f"{opening}>{_escape(first)}{closing}"
                    element._count = 0
                    return element
                if type(first) is Element:
                    # Extend a run of identical wrappers, or start one around a flat
                    # element with the same tag, without copying the child's HTML.
                    count = first._count
                    element = _new(type(self))
                    element._tag = definition
                    if first._tag is definition:
                        element._inner = first._inner if count else first._html
                        element._count = count + 1
                        return element
                    if count:
                        # Link a chain of other tags; its HTML is materialized when read.
                        element._inner = first
                        element._count = 1
                        return element
                    inner = first._html
                    html = f"{opening}>{inner}{closing}"
                    element._html = (
                        _BoundString(html, _shift(inner._slots, len(opening) + 1))
                        if type(inner) is _BoundString
                        else html
                    )
                    element._count = 0
                    return element
                if type(first) is int:
                    element = _new(type(self))
                    element._tag = definition
                    element._html = f"{opening}>{first}{closing}"
                    element._count = 0
                    return element
            if (
                first is _MISSING
                and not self._count
                and len(self._html) == len(opening) + len(closing) + 1
            ):
                # Nothing to replace or merge: an element without children stays as it is.
                return self
        # A missing first child means no positional children at all. Several children
        # join once with the tags around them, rather than joining and then wrapping,
        # so a large document is written once per level instead of twice.
        if first is _MISSING:
            html = f"{opening}>{closing}"
        elif not closing:
            raise ValueError(f"The {tag} element cannot have children")
        elif children:
            # Appending in a loop costs less than a comprehension and a separate scan,
            # and rendering the first child apart avoids packing it with the rest.
            content = (
                first._html
                if type(first) is Element
                else _escape(first)
                if type(first) is str
                else _render_child(first)
            )
            bound = type(content) is _BoundString
            parts = [opening, ">", content]
            for child in children:
                content = (
                    child._html
                    if type(child) is Element
                    else _escape(child)
                    if type(child) is str
                    else _render_child(child)
                )
                if type(content) is _BoundString:
                    bound = True
                parts.append(content)
            parts.append(closing)
            html = _join(parts) if bound else "".join(parts)
        elif type(first) is str:
            html = f"{opening}>{_escape(first)}{closing}"
        elif isinstance(first, (list, tuple)):
            parts = [opening, ">"]
            bound = False
            for child in first:
                if type(child) is Element:
                    content = child._html
                elif type(child) is str:
                    parts.append(_escape(child))
                    continue
                else:
                    content = _render_child(child)
                if type(content) is _BoundString:
                    bound = True
                parts.append(content)
            parts.append(closing)
            html = _join(parts) if bound else "".join(parts)
        else:
            content = first._html if type(first) is Element else _render_child(first)
            html = f"{opening}>{content}{closing}"
            if type(content) is _BoundString:
                # The content follows the opening tag, whose own slots stay in place.
                shifted = _shift(content._slots, len(opening) + 1)
                if type(opening) is _BoundString:
                    shifted = opening._slots + shifted
                html = _BoundString(html, shifted)
        if not plain:
            if type(opening) is _BoundString and type(html) is str:
                # The opening tag starts the element, so its slots keep their offsets.
                html = _BoundString(html, opening._slots)
            if tag in _NEWLINE_TAGS and first is not _MISSING:
                html = _keep_newline(html, len(opening) + 1)
        element = _new(type(self))
        element._tag = definition
        element._html = html
        element._count = 0
        return element

    def __getitem__(self, children: Child, /) -> Self:
        """Replace children, as in ``p(class_="intro")["Hello"]``.

        Several children separated by commas arrive as one tuple, which is
        unpacked so they render as they would in a call.
        """
        if isinstance(children, tuple):
            return self.__call__(*children)
        return self.__call__(children)

    # Defining __getitem__ alone would make an element iterable through the legacy
    # sequence protocol, and that loop would never end.
    __iter__ = None

    def repeat(self, items: Iterable[object], /) -> Fragment:
        """Render one element per item.

        An element containing ``bind()`` placeholders is a template: each item
        fills its placeholders, and a whole bound attribute follows the usual
        rules for ``None``, ``False``, and ``True``. Without placeholders, each
        item replaces the children and the attributes are reused.
        """
        html = self._html
        if isinstance(html, _BoundString):
            if html._template is None:
                html._template = _template(html)
            return _fill(html._template, items)
        tag, _, opening, closing, _ = self._tag
        if not closing:
            raise ValueError(f"The {tag} element cannot have children")
        contents: list[str] = []
        bound = False
        escape = _escape
        for item in items:
            if type(item) is str:
                contents.append(escape(item))
            else:
                content = _render_child(item)
                if type(content) is _BoundString:
                    bound = True
                contents.append(content)
        if not contents:
            return Fragment._from_rendered("")
        if tag in _NEWLINE_TAGS:
            contents = [_keep_newline(content, 0) for content in contents]
        # Fold the outer tags into the first and last items so one join writes the result.
        contents[0] = f"{opening}>" + contents[0]
        contents[-1] = contents[-1] + closing
        separator = f"{closing}{opening}>"
        return Fragment._from_rendered(
            _join(contents, separator) if bound else separator.join(contents)
        )

    def __reduce__(
        self,
    ) -> tuple[Callable[[type[Self], _Tag, str], Self], tuple[type[Self], _Tag, str]]:
        """Return reconstruction data preserving the tag and rendered HTML."""
        return _element, (type(self), self._tag, self._html)
