from strictdoc.helpers.deprecation_engine import DEPRECATION_ENGINE
from strictdoc.html.html_templates import HTMLTemplates

DEPRECATION_ENGINE.add_message(
    "strictdoc.export.html.html_templates",
    (
        "WARNING: Importing HTMLTemplates from "
        "'strictdoc.export.html.html_templates' is deprecated. "
        "Use 'strictdoc.html.html_templates' instead."
    ),
)

__all__ = ("HTMLTemplates",)
