import re
from typing import ClassVar, List, Optional, Union

from fixit import Invalid, LintRule, Valid
from libcst import Expr, SimpleString
from libcst.metadata import ParentNodeProvider, PositionProvider

from .check_comments import starts_with_code_word

RESERVED_STRINGS = ["@relation", "FIXME", "http"]

# A first line that ends with one of these characters is a complete sentence,
# or it introduces the text that follows, for example a list after a colon.
FIRST_LINE_ENDINGS = (".", ":", "!", "?", ">", "`")

LAST_LINE_ENDINGS = (".", ")", "]", "!", "?", ">", "`")

# A last line that ends with a quote ends with a string literal, for example
# in an example: - "int a" -> "int". A dot after the last significant
# character would end up inside the string literal.
QUOTE_CHARACTERS = ('"', "'")


# A list item: "- item", "* item" or "1. item". The items of a list often do
# not end with a dot, so a dot after the last item makes the list
# inconsistent.
LIST_ITEM_REGEX = re.compile(r"^\s*([-*]|\d+\.)\s")


def is_list_item(line: str) -> bool:
    return LIST_ITEM_REGEX.match(line) is not None


def is_code_line(line: str, column: int) -> bool:
    """
    Check if a line of a docstring shows code instead of a sentence.

    A line that ends with a quote ends with a string literal. A line that is
    indented deeper than the text of the docstring shows a code example or
    continues a list item.
    """

    if line.rstrip().endswith(QUOTE_CHARACTERS):
        return True
    # A line that is one word with digits or symbols is data, for example
    # a multipart boundary such as ------WebKitFormBoundary7MA4--.
    word = line.strip()
    if " " not in word and re.search(r"[^A-Za-z.,;:!?']", word) is not None:
        return True
    indentation = len(line) - len(line.lstrip(" "))
    return indentation > column


def find_first_significant_char_index(text: str) -> Optional[int]:
    for i, char in enumerate(text):
        if char not in {'"', " ", "\t", "#", "\n"}:
            return i
    return None


def should_check_string(string: str) -> bool:
    return not any(rs in string for rs in RESERVED_STRINGS)


def find_last_significant_char_index(text: str) -> Optional[int]:
    for i in range(len(text) - 1, -1, -1):
        if text[i] not in {'"', " ", "\t", "#", "\n"}:
            return i
    return None


class StrictDoc_CheckDocStringsRule(LintRule):
    METADATA_DEPENDENCIES = (
        ParentNodeProvider,
        PositionProvider,
    )

    VALID: ClassVar[List[Union[str, Valid]]] = [
        Valid(
            """
            def f():
                \"\"\"
                Return the value.
                \"\"\"
            """
        ),
        Valid(
            """
            def f():
                \"\"\"
                Validate the message against these rules:

                - The title is short.
                - The body explains the change.
                \"\"\"
            """
        ),
        Valid(
            """
            def f():
                \"\"\"
                Convert a parameter.

                Examples:
                - "int a" -> "int"
                \"\"\"
            """
        ),
        Valid(
            """
            def f():
                \"\"\"
                Create the file name.

                Example:
                - "coverage.html", "src/functions.cpp"
                  -> "coverage.functions.cpp.html"
                \"\"\"
            """
        ),
        Valid(
            """
            def f():
                \"\"\"
                `mode` is "insert" or "edit".
                \"\"\"
            """
        ),
        Valid(
            """
            def f():
                r\"\"\"
                Return the pattern of a raw docstring.

                The pattern is \\d+.
                \"\"\"
            """
        ),
        Valid(
            """
            def f():
                \"\"\"
                Return the cache folder.

                - Windows: %LOCALAPPDATA%/strictdoc/cache
                - Linux: ~/.cache/strictdoc
                \"\"\"
            """
        ),
        Valid(
            """
            \"\"\"
            @relation(REQ-1, scope=file)
            @relation(REQ-2, scope=file)
            \"\"\"
            """
        ),
        Valid(
            """
            def f():
                \"\"\"
                Use it on a card. <sdoc-node-uid>
                \"\"\"
            """
        ),
        Valid(
            """
            def f():
                \"\"\"
                Does the function return a value?

                It returns a value only when the input is valid!
                \"\"\"
            """
        ),
    ]
    INVALID: ClassVar[List[Union[str, Invalid]]] = [
        Invalid(
            """
            def f():
                r\"\"\"Return the pattern \\d+.\"\"\"
            """,
            expected_replacement="""
            def f():
                r\"\"\"
                Return the pattern \\d+.
                \"\"\"
            """,
        ),
        Invalid(
            """
            def f():
                \"\"\"
                test image upload on a new node.
                \"\"\"
            """,
            expected_replacement="""
            def f():
                \"\"\"
                Test image upload on a new node.
                \"\"\"
            """,
        ),
        Invalid(
            """
            def f():
                \"\"\"Return the value.\"\"\"
            """,
            expected_replacement="""
            def f():
                \"\"\"
                Return the value.
                \"\"\"
            """,
        ),
        Invalid(
            """
            def f():
                \"\"\"
                Return the value
                \"\"\"
            """,
            expected_replacement="""
            def f():
                \"\"\"
                Return the value.
                \"\"\"
            """,
        ),
    ]

    def visit_SimpleString(self, node: "SimpleString") -> Optional[bool]:
        parent = self.get_metadata(ParentNodeProvider, node)

        if isinstance(parent, Expr):
            # A docstring can have a string prefix, for example r for a raw
            # docstring. The prefix is kept and added back to the result.
            prefix_length = len(node.value) - len(node.value.lstrip("rRuUbBfF"))
            prefix = node.value[:prefix_length]
            value = node.value[prefix_length:]
            # A string statement in single quotes is not a docstring.
            if not value.startswith('"""'):
                return True

            # A file with Windows line endings has docstrings with CRLF. The
            # patched docstring keeps the line endings of the original.
            newline = "\r\n" if "\r\n" in value else "\n"
            node_strings = value.splitlines(keepends=False)
            if len(node_strings) == 0:
                return True

            position = self.get_metadata(PositionProvider, node)
            column = position.start.column

            if node_strings[0] != '"""':
                node_strings[0] = " " * column + node_strings[0][3:]
                node_strings.insert(0, '"""')

            if node_strings[-1].strip(" ") != '"""':
                node_strings[-1] = node_strings[-1][:-3]
                node_strings.append(" " * column + '"""')

            # A first line with a marker, for example @relation, is not a
            # summary, so it needs no empty line after it.
            if node_strings[2].strip() not in (
                '"""',
                "",
            ) and should_check_string(node_strings[1]):
                self.report(
                    node,
                    "The first line of a docstring must be separated "
                    "with an empty line from the rest of the docstring comment.",
                )
                return True

            if (should_check_string(node_strings[1])) and not node_strings[
                1
            ].endswith(FIRST_LINE_ENDINGS):
                node_strings[1] += "."

            # node_strings[0] is the line with the opening quotes, so the
            # first line of text is node_strings[1].
            first_index = find_first_significant_char_index(node_strings[1])
            if (
                first_index is not None
                and should_check_string(node_strings[1])
                and node_strings[1][first_index].islower()
                and not starts_with_code_word(node_strings[1], first_index)
            ):
                node_strings[1] = (
                    node_strings[1][:first_index]
                    + node_strings[1][first_index].upper()
                    + node_strings[1][first_index + 1 :]
                )

            if (
                len(node_strings) > 3
                and should_check_string(node_strings[-2])
                and not is_code_line(node_strings[-2], column)
                and not is_list_item(node_strings[-2])
            ):
                last_index = find_last_significant_char_index(node_strings[-2])
                if (
                    last_index is not None
                    and node_strings[-2].rstrip()[last_index]
                    not in LAST_LINE_ENDINGS
                ):
                    node_strings[-2] = (
                        node_strings[-2][:last_index]
                        + node_strings[-2][last_index]
                        + "."
                        + node_strings[-2][last_index + 1 :]
                    )

            patched_value = prefix + newline.join(node_strings)

            if patched_value != node.value:
                self.report(
                    node,
                    (
                        "The docstring comment's first sentence must start with "
                        "a capital letter and end with a dot. Additionally, "
                        "and extended comment that follows the first line must "
                        "be separated from the first sentence with an empty line. "
                        "The last sentence must end with a dot."
                    ),
                    replacement=SimpleString(patched_value),
                )

        return True
