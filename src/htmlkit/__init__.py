"""Create HTML elements, fragments, and documents using Python objects."""

from . import elements, tags
from .elements import *
from .tags import *

__all__ = elements.__all__ + tags.__all__
