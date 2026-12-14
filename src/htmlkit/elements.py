"""Construct and render HTML elements, fragments, and trusted markup."""

from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from enum import Enum
from typing import Any, Protocol, Self, overload

# markupsafe's C escaper visits every character once and returns the same object when
# nothing needs escaping. Calling it directly costs less than any Python wrapper, and a
# single pass never degrades on text dense with special characters.
from markupsafe import _escape_inner as _escape

from ._bindings import (
    BoundString,
    Slot,
    Template,
    attribute_slots,
    bind,
    compile_template,
    each,
    escape_bound,
    join,
    keep_newline,
    shift,
)
from ._definitions import (
    ATTRIBUTE_NAMES,
    NEWLINE_TAGS,
    Attribute,
    Tag,
    attribute_name,
    check_duplicates,
    opening_tag,
    tag_definition,
)

__all__ = [
    "Attribute",
    "Child",
    "Element",
    "Fragment",
    "Raw",
    "SupportsHtml",
    "bind",
    "comment",
    "each",
]


class SupportsHtml(Protocol):
    """Objects that expose already escaped HTML through ``__html__()``."""

    def __html__(self) -> str:
        """Return HTML that can be inserted without further escaping."""
        ...


class _ChildList(Protocol):
    """A read-only view of a list of renderable children.

    A mutable list[Child] would reject narrower lists such as list[Element].
    """

    def __iter__(self) -> Iterator[Child]: ...

    @overload
    def __getitem__(self, index: int, /) -> Child: ...

    @overload
    def __getitem__(self, index: slice, /) -> Sequence[Child]: ...

    # A list result distinguishes lists from bytes, ranges, and other sequences.
    # Iteration and indexing already constrain the item type.
    def copy(self) -> list[Any]: ...


type Child = str | int | SupportsHtml | None | _ChildList | tuple[Child, ...]

_new = object.__new__


class _Missing(Enum):
    CHILD = 0


_MISSING = _Missing.CHILD


def _fill(template: Template, items: Iterable[object]) -> Fragment:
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
                if type(content) is BoundString:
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
                if type(content) is BoundString:
                    # A placeholder value makes this row a template of its own.
                    content = escape_bound(content)
                    if name is None:
                        content = BoundString(content, attribute_slots(content, None, 0))
                    else:
                        prefix = f' {name}="'
                        content = BoundString(
                            f'{prefix}{content}"',
                            attribute_slots(content, name, len(prefix)),
                        )
                    bound = True
                    del attribute
                    parts[slot] = content
                    continue
                content = escape(content)
            else:
                raise _attribute_error(attribute)
            if name is not None:
                content = f' {name}="{content}"'
            # Do not retain converted attribute values during the next getter.
            del attribute
            parts[slot] = content
        if bound:
            rendered.append(join(parts))
            bound_rows = True
        else:
            rendered.append("".join(parts))
    return Fragment._from_rendered(join(rendered) if bound_rows else "".join(rendered))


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
        if type(part) is BoundString:
            return parts, True
    return parts, False


def _render_child(child: object) -> str:
    if type(child) is Element:
        return child._html
    if type(child) is str:
        return _escape(child)
    if isinstance(child, BoundString):
        return escape_bound(child)
    if child is None:
        return ""
    if type(child) is int:
        return str(child)
    if child is False or child is True:
        # Render nothing, so ``condition and child`` can omit a child.
        return ""
    if isinstance(child, (list, tuple)):
        parts, bound = _render_all(child)
        return join(parts) if bound else "".join(parts)
    if isinstance(child, _Markup):
        return child._html
    html = getattr(child, "__html__", None)
    if html is not None:
        return str(html())
    if isinstance(child, (str, int)):
        return _render_child(str(child))
    raise _child_error(child)


def _child_error(child: object) -> TypeError:
    """Build the error for an unsupported child, naming the fix for common mistakes."""
    if isinstance(child, Mapping):
        return TypeError('Pass attributes as keywords, such as class_="intro", not dictionaries')
    if isinstance(child, float):
        hint = 'format it as text, such as f"{value:.2f}"'
    elif isinstance(child, (bytes, bytearray)):
        hint = "decode it to text"
    elif isinstance(child, Iterator):
        hint = "collect it in a list or pass it to Fragment.from_iterable()"
    else:
        hint = "use text, an integer, an element, a fragment, a list, or a tuple"
    return TypeError(f"Unsupported HTML child: {type(child).__name__}; {hint}")


def _attribute_error(value: object) -> TypeError:
    """Build the error for an unsupported attribute value, naming the fix."""
    if isinstance(value, (list, tuple, set, frozenset)):
        hint = 'join the values into one string, such as " ".join(values)'
    else:
        hint = "use a string, a number, True, False, or None"
    return TypeError(f"Unsupported HTML attribute value: {type(value).__name__}; {hint}")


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
        return cls._from_rendered(join(parts) if bound else "".join(parts))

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


def _element[E: Element](cls: type[E], tag: Tag, html: str) -> E:
    """Construct an element from its definition and fully rendered HTML."""
    if len(tag) == 4:
        # Elements pickled before definitions recorded the plain flag lack it.
        name, _, opening, closing = tag
        tag = (*tag, bool(closing) and name not in NEWLINE_TAGS and type(opening) is str)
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
    _tag: Tag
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
            if type(node) is BoundString:
                html = BoundString(html, shift(node.slots, len(prefix)))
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
        if type(node) is BoundString:
            html = BoundString(html, shift(node.slots, len(prefix)))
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
        definition = tag_definition(tag)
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
            names = ATTRIBUTE_NAMES
            merged: dict[str, Attribute] = {}
            slots: list[Slot] | None = None
            if base:
                # Normalize the new keywords first. New names follow the inherited ones,
                # so only they are rendered onto the inherited opening tag. A name that
                # overrides an inherited entry keeps its place, so the whole set is
                # rendered again from the bare tag.
                for keyword, value in attributes.items():
                    merged[names.get(keyword) or attribute_name(keyword)] = value
                if len(merged) != len(attributes):
                    check_duplicates(attributes)
                attributes = merged
                merged = base | merged
                if len(merged) == len(base) + len(attributes):
                    if type(opening) is BoundString:
                        # Appending keeps the inherited placeholder offsets.
                        slots = list(opening.slots)
                else:
                    attributes = merged
                    opening = opening_tag(tag)
            # Inherited names are already normalized. Fresh attributes are normalized
            # while growing the opening tag, avoiding a separate pass. Reading each
            # value by its key costs less than building the pairs of ``items()``.
            for keyword in attributes:
                value = attributes[keyword]
                if base:
                    name = keyword
                else:
                    name = names.get(keyword) or attribute_name(keyword)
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
                    if type(text) is BoundString:
                        text = escape_bound(text)
                        prefix = f' {name}="'
                        if slots is None:
                            slots = []
                        slots.extend(shift(attribute_slots(text, name, len(prefix)), len(opening)))
                        opening = f'{opening}{prefix}{text}"'
                    else:
                        opening = f'{opening} {name}="{_escape(text)}"'
                else:
                    raise _attribute_error(value)
            if not base and len(merged) != len(attributes):
                check_duplicates(attributes)
            if slots:
                opening = BoundString(opening, tuple(slots))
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
                        BoundString(html, shift(inner.slots, len(opening) + 1))
                        if type(inner) is BoundString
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
            bound = type(content) is BoundString
            parts = [opening, ">", content]
            for child in children:
                content = (
                    child._html
                    if type(child) is Element
                    else _escape(child)
                    if type(child) is str
                    else _render_child(child)
                )
                if type(content) is BoundString:
                    bound = True
                parts.append(content)
            parts.append(closing)
            html = join(parts) if bound else "".join(parts)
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
                if type(content) is BoundString:
                    bound = True
                parts.append(content)
            parts.append(closing)
            html = join(parts) if bound else "".join(parts)
        else:
            content = first._html if type(first) is Element else _render_child(first)
            html = f"{opening}>{content}{closing}"
            if type(content) is BoundString:
                # The content follows the opening tag, whose own slots stay in place.
                shifted = shift(content.slots, len(opening) + 1)
                if type(opening) is BoundString:
                    shifted = opening.slots + shifted
                html = BoundString(html, shifted)
        if not plain:
            if type(opening) is BoundString and type(html) is str:
                # The opening tag starts the element, so its slots keep their offsets.
                html = BoundString(html, opening.slots)
            if tag in NEWLINE_TAGS and first is not _MISSING:
                html = keep_newline(html, len(opening) + 1)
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
        if isinstance(html, BoundString):
            if html.template is None:
                html.template = compile_template(html)
            return _fill(html.template, items)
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
                if type(content) is BoundString:
                    bound = True
                contents.append(content)
        if not contents:
            return Fragment._from_rendered("")
        if tag in NEWLINE_TAGS:
            contents = [keep_newline(content, 0) for content in contents]
        # Fold the outer tags into the first and last items so one join writes the result.
        contents[0] = f"{opening}>" + contents[0]
        contents[-1] = contents[-1] + closing
        separator = f"{closing}{opening}>"
        return Fragment._from_rendered(
            join(contents, separator) if bound else separator.join(contents)
        )

    def __reduce__(
        self,
    ) -> tuple[Callable[[type[Self], Tag, str], Self], tuple[type[Self], Tag, str]]:
        """Return reconstruction data preserving the tag and rendered HTML."""
        return _element, (type(self), self._tag, self._html)
