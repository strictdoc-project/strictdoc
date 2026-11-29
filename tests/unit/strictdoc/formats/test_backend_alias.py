import importlib
import sys

import pytest
from pytest import CaptureFixture

from strictdoc.formats.sdoc.models import node as node_module
from strictdoc.formats.sdoc.models.node import SDocNode
from strictdoc.helpers.deprecation_engine import DEPRECATION_ENGINE


def forget_backend_alias() -> None:
    for module_name_ in list(sys.modules):
        if module_name_ == "strictdoc.backend" or module_name_.startswith(
            "strictdoc.backend."
        ):
            del sys.modules[module_name_]
    DEPRECATION_ENGINE.deprecations.pop("strictdoc.backend", None)


def test_backend_module_is_the_formats_module(
    capsys: CaptureFixture[str],
) -> None:
    forget_backend_alias()

    module = importlib.import_module("strictdoc.backend.sdoc.models.node")

    assert module is node_module
    captured = capsys.readouterr()
    assert "'strictdoc.backend' is deprecated" in captured.out
    assert "'strictdoc.formats'" in captured.out
    forget_backend_alias()


def test_from_import_returns_the_same_class() -> None:
    forget_backend_alias()

    from strictdoc.backend.sdoc.models.node import (  # noqa: PLC0415
        SDocNode as DeprecatedSDocNode,
    )

    assert DeprecatedSDocNode is SDocNode
    forget_backend_alias()


def test_backend_package_is_the_formats_package() -> None:
    forget_backend_alias()

    package = importlib.import_module("strictdoc.backend.sdoc.models")

    assert package is importlib.import_module("strictdoc.formats.sdoc.models")
    forget_backend_alias()


def test_missing_module_raises_module_not_found_error() -> None:
    forget_backend_alias()

    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("strictdoc.backend.does_not_exist")
    forget_backend_alias()
