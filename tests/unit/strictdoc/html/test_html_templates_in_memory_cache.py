"""
Test the in-memory cache of the loaded Jinja templates.

The Jinja environment of the HTML export keeps the loaded templates in a
plain dict without a size limit, not in the default LRU cache of Jinja. See
JINJA_TEMPLATE_CACHE_SIZE for the reasons.
"""

from strictdoc.html.html_templates import HTMLTemplates

TEMPLATE = "features/document/index.jinja"


def test_templates_use_unbounded_cache() -> None:
    environment = HTMLTemplates.create().jinja_environment().environment

    assert type(environment.cache) is dict
    template = environment.get_template(TEMPLATE)
    assert environment.get_template(TEMPLATE) is template
    assert len(environment.cache) > 0
