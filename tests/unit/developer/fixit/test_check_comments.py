from fixit.testing import add_lint_rule_tests_to_module

from developer.fixit.check_comments import (
    StrictDoc_CheckCommentsRule,
    ends_with_closing_parenthesis_without_dot,
    is_indented_line,
    is_separator_line,
    starts_with_code_word,
)

# Generate one unittest test case for each VALID and INVALID example of the
# rule.
add_lint_rule_tests_to_module(globals(), [StrictDoc_CheckCommentsRule()])


def test_starts_with_code_word() -> None:
    assert starts_with_code_word("# os.path.normpath() changes", 2)
    assert starts_with_code_word("# project_root is a folder", 2)
    assert starts_with_code_word("# task.md disables Move", 2)
    assert starts_with_code_word("# textContent of the element", 2)
    assert starts_with_code_word("# utf-8-sig strips the BOM", 2)
    assert starts_with_code_word("# cargo-nextest records", 2)
    assert not starts_with_code_word("# the folder of the project", 2)
    assert not starts_with_code_word("# show.", 2)
    assert not starts_with_code_word("# start: on the tree", 2)


def test_is_separator_line() -> None:
    assert is_separator_line("# ---------------------------")
    assert is_separator_line("# Export ---------------------")
    assert is_separator_line("# =====")
    assert is_separator_line("# )")
    assert not is_separator_line("# A comment - with a hyphen")


def test_ends_with_closing_parenthesis_without_dot() -> None:
    assert ends_with_closing_parenthesis_without_dot("# Block (tilde)")
    assert not ends_with_closing_parenthesis_without_dot("# See render()")
    assert not ends_with_closing_parenthesis_without_dot("# (See this.)")
    assert not ends_with_closing_parenthesis_without_dot("# (path, size)")
    assert not ends_with_closing_parenthesis_without_dot("# A sentence.")


def test_is_indented_line() -> None:
    assert is_indented_line("#       ![](_assets/picture.svg)")
    assert is_indented_line("#   group 3: content")
    assert not is_indented_line("# A comment.")
