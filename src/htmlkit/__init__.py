"""Build HTML documents with Python objects."""

from . import tags
from .elements import Attribute, Child, Element, Fragment, Raw, SupportsHtml, bind, comment, each
from .tags import *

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
] + tags.__all__
