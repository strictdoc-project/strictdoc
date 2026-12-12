"""
Test the Jinja bytecode cache of HTMLTemplates.

HTMLTemplates keep the compiled Jinja templates in the Jinja bytecode cache,
so that a later run loads a template instead of compiling it again.
"""

import os
import tempfile
from pathlib import Path
from typing import Any, List

import pytest
from jinja2 import Environment, FileSystemBytecodeCache

from strictdoc.html.html_templates import HTMLTemplates

TEMPLATE = "features/document/index.jinja"


@pytest.fixture(name="temporary_folder")
def fixture_temporary_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Path:
    # Jinja creates its default cache folder in the temporary folder of the
    # system. The test uses its own temporary folder instead.
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    return tmp_path


def _bytecode_cache(environment: Environment) -> FileSystemBytecodeCache:
    bytecode_cache = environment.bytecode_cache
    assert isinstance(bytecode_cache, FileSystemBytecodeCache)
    return bytecode_cache


def _cache_files(environment: Environment) -> List[str]:
    return [
        str(path_)
        for path_ in Path(_bytecode_cache(environment).directory).glob(
            "__jinja2_*.cache"
        )
    ]


def test_01_templates_use_the_default_cache_folder_of_jinja(
    temporary_folder: Path,
) -> None:
    environment = HTMLTemplates.create().jinja_environment().environment

    cache_folder = Path(_bytecode_cache(environment).directory)

    if os.name == "nt":
        # On Windows, the temporary folder belongs to the user, and Jinja
        # uses it directly.
        assert cache_folder == temporary_folder
    else:
        # On POSIX systems, Jinja creates a folder of the user in the
        # temporary folder.
        assert cache_folder.parent == temporary_folder


def test_02_a_used_template_is_stored_in_the_cache(
    temporary_folder: Path,  # noqa: ARG001
) -> None:
    environment = HTMLTemplates.create().jinja_environment().environment
    assert _cache_files(environment) == []

    environment.get_template(TEMPLATE)

    assert len(_cache_files(environment)) == 1


def test_03_new_templates_load_a_cached_template_without_compiling(
    temporary_folder: Path,  # noqa: ARG001
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    HTMLTemplates.create().jinja_environment().get_template(TEMPLATE)

    def compile_must_not_run(*_args: Any, **_kwargs: Any) -> None:
        msg = "The template must come from the cache."
        raise AssertionError(msg)

    monkeypatch.setattr(Environment, "compile", compile_must_not_run)

    # A new HTMLTemplates object stands for a new run of StrictDoc.
    templates = HTMLTemplates.create()

    assert templates.jinja_environment().get_template(TEMPLATE) is not None
