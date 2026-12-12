"""
Report long dashes, for example the em dash, in Python comments and strings.

Comments, docstrings and messages use a hyphen, a colon or a comma instead of
a long dash. A user-facing title can keep a long dash with a lint-ignore
comment on the line or on the line above:

    # lint-ignore: StrictDoc_NoLongDashes
    return "404 \u2014 Page Not Found"

Ruff reports the en dash with RUF001, RUF002 and RUF003, but not the em dash.
"""

from typing import ClassVar, List, Optional, Union

from fixit import Invalid, LintRule, Valid
from libcst import Comment, FormattedStringText, SimpleString

LONG_DASHES = {
    "\u2012": "FIGURE DASH",
    "\u2013": "EN DASH",
    "\u2014": "EM DASH",
    "\u2015": "HORIZONTAL BAR",
    "\u2e3a": "TWO-EM DASH",
    "\u2e3b": "THREE-EM DASH",
}


def find_long_dash(text: str) -> Optional[str]:
    for char in text:
        if char in LONG_DASHES:
            return char
    return None


class StrictDoc_NoLongDashesRule(LintRule):
    VALID: ClassVar[List[Union[str, Valid]]] = [
        Valid("# A comment - with a hyphen."),
        Valid('message = "A message: with a colon."'),
        Valid('"""A docstring, with a comma."""'),
        Valid(
            """
            # lint-ignore: StrictDoc_NoLongDashes
            title = "404 \u2014 Page Not Found"
            """
        ),
    ]
    INVALID: ClassVar[List[Union[str, Invalid]]] = [
        Invalid("# A comment \u2014 with an em dash."),
        Invalid("# A comment \u2013 with an en dash."),
        Invalid('message = "A message \u2014 with an em dash."'),
        Invalid('"""A docstring \u2014 with an em dash."""'),
        Invalid('message = f"A message {value} \u2014 with an em dash."'),
    ]

    def _check(
        self, node: Union[Comment, SimpleString, FormattedStringText]
    ) -> None:
        char = find_long_dash(node.value)
        if char is not None:
            self.report(
                node,
                (
                    f"Do not use the {LONG_DASHES[char]} (U+{ord(char):04X}). "
                    "Use a hyphen, a colon or a comma instead. A user-facing "
                    "title can keep it with a lint-ignore comment."
                ),
            )

    def visit_Comment(self, node: Comment) -> None:
        self._check(node)

    def visit_SimpleString(self, node: SimpleString) -> None:
        self._check(node)

    def visit_FormattedStringText(self, node: FormattedStringText) -> None:
        self._check(node)
