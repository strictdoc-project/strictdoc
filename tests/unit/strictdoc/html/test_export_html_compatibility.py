import importlib
import sys
from types import ModuleType

import pytest

from strictdoc.helpers.deprecation_engine import DEPRECATION_ENGINE
from strictdoc.html.html_templates import HTMLTemplates
from strictdoc.html.renderers.link_renderer import LinkRenderer


def import_deprecated_module(module_name: str) -> ModuleType:
    sys.modules.pop(module_name, None)
    DEPRECATION_ENGINE.deprecations.pop(module_name, None)
    return importlib.import_module(module_name)


def forget_deprecation(module_name: str) -> None:
    DEPRECATION_ENGINE.deprecations.pop(module_name, None)


def test_deprecated_html_templates_module(
    capsys: pytest.CaptureFixture[str],
) -> None:
    module_name = "strictdoc.export.html.html_templates"
    module = import_deprecated_module(module_name)

    assert module.HTMLTemplates is HTMLTemplates
    captured = capsys.readouterr()
    assert (
        "'strictdoc.export.html.html_templates' is deprecated" in captured.out
    )
    assert "'strictdoc.html.html_templates'" in captured.out
    forget_deprecation(module_name)


def test_deprecated_link_renderer_module(
    capsys: pytest.CaptureFixture[str],
) -> None:
    module_name = "strictdoc.export.html.renderers.link_renderer"
    module = import_deprecated_module(module_name)

    assert module.LinkRenderer is LinkRenderer
    captured = capsys.readouterr()
    assert (
        "'strictdoc.export.html.renderers.link_renderer' is deprecated"
        in captured.out
    )
    assert "'strictdoc.html.renderers.link_renderer'" in captured.out
    forget_deprecation(module_name)
