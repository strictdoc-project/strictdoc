from fixit.testing import add_lint_rule_tests_to_module

from developer.fixit.check_docstrings import StrictDoc_CheckDocStringsRule

# Generate one unittest test case for each VALID and INVALID example of the
# rule.
add_lint_rule_tests_to_module(globals(), [StrictDoc_CheckDocStringsRule()])
