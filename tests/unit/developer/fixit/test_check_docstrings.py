from pathlib import Path

from fixit.engine import LintRunner
from fixit.ftypes import Config
from fixit.testing import add_lint_rule_tests_to_module

from developer.fixit import check_docstrings
from developer.fixit.check_docstrings import (
    StrictDoc_CheckDocStringsRule,
    is_code_line,
    is_list_item,
)

# Generate one unittest test case for each VALID and INVALID example of the
# rule.
add_lint_rule_tests_to_module(globals(), [StrictDoc_CheckDocStringsRule()])


def test_is_code_line() -> None:
    assert is_code_line('    - "int a" -> "int"', 4)
    assert is_code_line('      -> "coverage.functions.cpp.html"', 4)
    assert is_code_line("    ------WebKitFormBoundary7MA4--", 4)
    assert not is_code_line("    Return the value", 4)
    assert not is_code_line("    Done", 4)


def test_is_list_item() -> None:
    assert is_list_item("    - Linux: ~/.cache/strictdoc")
    assert is_list_item("    * An item")
    assert is_list_item("    3. Workspace folder name")
    assert not is_list_item("    Return the value.")


def get_violations(source: bytes) -> list[str]:
    # add_lint_rule_tests_to_module() replaces the rule name in this module
    # with a test case class, so the rule is created from its module.
    rule = check_docstrings.StrictDoc_CheckDocStringsRule()
    path = Path("test.py")
    runner = LintRunner(path, source)
    violations = runner.collect_violations([rule], Config(path=path))
    return [violation.message for violation in violations]


def test_windows_line_endings() -> None:
    source = b'def f():\r\n    """\r\n    Return the value.\r\n    """\r\n'
    assert get_violations(source) == []

    source = b'def f():\r\n    """\r\n    Return the value\r\n    """\r\n'
    assert len(get_violations(source)) == 1
