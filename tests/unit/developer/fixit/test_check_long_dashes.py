from fixit.testing import add_lint_rule_tests_to_module

from developer.fixit.check_long_dashes import (
    StrictDoc_NoLongDashesRule,
    find_long_dash,
)

# Generate one unittest test case for each VALID and INVALID example of the
# rule.
add_lint_rule_tests_to_module(globals(), [StrictDoc_NoLongDashesRule()])


def test_find_long_dash() -> None:
    assert find_long_dash("A hyphen - and a minus.") is None
    assert find_long_dash("An en dash \u2013 here.") == "\u2013"
    assert find_long_dash("An em dash \u2014 here.") == "\u2014"
    assert find_long_dash("A horizontal bar \u2015 here.") == "\u2015"
