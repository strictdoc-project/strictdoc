import os

from strictdoc.core.project_config import ProjectConfig
from strictdoc.formats.rst.rst_to_html_fragment_writer import (
    RstToHtmlFragmentWriter,
)

FIXTURES_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "fixtures")
)


def test_01() -> None:
    rst_input = """\
:rawhtml:`<a href="foo.bar">LINK</a>`\
"""

    project_config = ProjectConfig.default_config()
    html_output = RstToHtmlFragmentWriter(
        project_config=project_config, context_document=None
    ).write(rst_input, use_cache=False)
    assert (
        html_output
        == """\
<div class="document">
<p><a href="foo.bar">LINK</a></p>
</div>
"""
    )
