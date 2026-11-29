from strictdoc.helpers.deprecation_engine import DEPRECATION_ENGINE
from strictdoc.html.renderers.link_renderer import LinkRenderer

DEPRECATION_ENGINE.add_message(
    "strictdoc.export.html.renderers.link_renderer",
    (
        "WARNING: Importing LinkRenderer from "
        "'strictdoc.export.html.renderers.link_renderer' is deprecated. "
        "Use 'strictdoc.html.renderers.link_renderer' instead."
    ),
)

__all__ = ("LinkRenderer",)
