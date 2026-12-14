"""
Test that an HTMLTemplates object is pickled as a reference.

An HTMLTemplates object is pickled as a reference, so that the tasks of the
parallelizer can carry it to worker processes. Unpickling returns the
HTMLTemplates object of the receiving process.
"""

import multiprocessing
import pickle
from concurrent.futures import ProcessPoolExecutor

import pytest

from strictdoc.html import html_templates as html_templates_module
from strictdoc.html.html_templates import HTMLTemplates

TEMPLATE = "features/document/index.jinja"


def _forget_templates_of_this_process(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Remove the HTMLTemplates object of this process.

    A worker process that is not forked starts without an HTMLTemplates
    object.
    """
    monkeypatch.setattr(
        html_templates_module, "_html_templates_of_this_process", None
    )


def test_01_templates_are_pickled_as_a_reference() -> None:
    templates = HTMLTemplates.create()
    # A Jinja environment cannot be pickled. The reference does not include
    # it.
    templates.jinja_environment().get_template(TEMPLATE)

    data = pickle.dumps(templates)

    assert len(data) < 1000
    assert pickle.loads(data) is templates  # noqa: S301


def test_02_templates_in_a_process_without_templates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    templates = HTMLTemplates.create()
    data = pickle.dumps(templates)
    _forget_templates_of_this_process(monkeypatch)

    unpickled_templates = pickle.loads(data)  # noqa: S301

    assert isinstance(unpickled_templates, HTMLTemplates)
    assert unpickled_templates is not templates
    assert unpickled_templates.jinja_environment().get_template(TEMPLATE)
    # The later tasks in the same process reuse the object.
    assert pickle.loads(data) is unpickled_templates  # noqa: S301


def test_03_templates_in_a_spawned_worker_process() -> None:
    templates = HTMLTemplates.create()

    # A spawned worker process starts without an HTMLTemplates object, like a
    # worker process on Windows. It must unpickle the templates from the
    # reference.
    with ProcessPoolExecutor(
        max_workers=1, mp_context=multiprocessing.get_context("spawn")
    ) as executor:
        is_templates_object = executor.submit(
            isinstance, templates, HTMLTemplates
        ).result()

    assert is_templates_object
