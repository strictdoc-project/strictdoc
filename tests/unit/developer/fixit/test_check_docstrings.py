from fixit.testing import add_lint_rule_tests_to_module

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
