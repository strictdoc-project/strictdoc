import re
from typing import ClassVar, List, Optional, Tuple, Union

from fixit import Invalid, LintRule, Valid
from libcst import Comment, Module
from libcst.metadata import ParentNodeProvider, PositionProvider

RESERVED_STRINGS = [
    "FIXME",
    "TODO",
    "fmt:",
    "http",
    "lint-fixme",
    "lint-ignore",
    "mypy:",
    "noqa",
    "pragma",
    "pylint",
    "@relation",
    "type:",
]


def find_first_significant_char_index(text: str) -> Optional[int]:
    for i, char in enumerate(text):
        if char not in {" ", "\t", "#", "\n"}:
            return i
    return None


# A word that contains one of these characters, a digit or a lowercase letter
# followed by an uppercase letter is a code name, for example os.path,
# project_root, task.md, utf-8-sig, cargo-nextest, b'...' or textContent. The
# case of a code name must not change.
CODE_WORD_REGEX = re.compile(r"[-_./()\[\]`'\"\\=:<>0-9]|[a-z][A-Z]")

# A comment that ends with 3 or more of these characters is a separator line,
# for example "# Export ------". It does not end with a dot.
SEPARATOR_REGEX = re.compile(r"[-=*~#_]{3,}$")


def should_check_string(string: str) -> bool:
    return not any(rs in string for rs in RESERVED_STRINGS)


def starts_with_code_word(text: str, first_index: int) -> bool:
    first_word = text[first_index:].split(maxsplit=1)[0]
    # A dot or a colon at the end of the word ends the sentence or the
    # word, for example "# show." or "# start: on the tree".
    first_word = first_word.rstrip(".,;:!?")
    return CODE_WORD_REGEX.search(first_word) is not None


def is_separator_line(text: str) -> bool:
    # A comment without letters or digits, for example "# )" in a block of
    # commented-out code, is not a sentence either.
    if not any(char.isalnum() for char in text):
        return True
    return SEPARATOR_REGEX.search(text.rstrip()) is not None


# A comment line with 2 or more spaces after the # is indented: it shows a
# code example or continues a list item, for example
# "#       ![](_assets/picture.svg)". It does not end with a dot.
INDENTED_LINE_REGEX = re.compile(r"^#\s{2,}\S")


def is_indented_line(text: str) -> bool:
    return INDENTED_LINE_REGEX.match(text) is not None


def ends_with_closing_parenthesis_without_dot(text: str) -> bool:
    """
    Check if a comment ends with a parenthesis that needs a dot after it.

    "# Fenced code block (tilde)" needs a dot. An empty call such as
    "# See render()", a sentence that ends inside the parentheses such as
    "# (See the guide.)" and a comment that is one parenthesized expression
    such as "# (path, modification time, size)" do not.
    """

    text = text.rstrip()
    body = text.lstrip("# \t")
    return (
        text.endswith(")")
        and not text.endswith(("()", ".)", "?)", "!)"))
        and not body.startswith("(")
    )


def find_last_significant_char_index(text: str) -> Optional[int]:
    for i in range(len(text) - 1, -1, -1):
        if text[i] not in {" ", "\t", "#", "\n"}:
            return i
    return None


class StrictDoc_CheckCommentsRule(LintRule):
    METADATA_DEPENDENCIES = (
        ParentNodeProvider,
        PositionProvider,
    )

    VALID: ClassVar[List[Union[str, Valid]]] = [
        Valid("# A comment that ends with a dot."),
        Valid("# Does it end with a question mark?"),
        Valid("# It works!"),
        Valid("# See render()"),
        Valid("# (See the guide.)"),
        Valid("# (path, modification time in nanoseconds, size in bytes)"),
        Valid("# The sentence continues after the code,"),
        Valid("# The sentence continues after the code;"),
        Valid("# os.path.normpath() changes the last component."),
        Valid("# project_root is the folder of the project."),
        Valid("# textContent of the element."),
        Valid("# utf-8-sig strips the BOM."),
        Valid("# cargo-nextest records no source location."),
        Valid("x = 1  # b'\\xef\\xbb\\xbf'."),
        Valid("# lint-ignore: StrictDoc_NoLongDashes"),
        Valid("# Export ----------------------------------"),
        Valid("# ------------------------------------------"),
        Valid("# )"),
        Valid(
            """
            # An image reference, for example:
            #       ![](_assets/picture.svg)
            """
        ),
        Valid("# A comment with a marker: @relation(REQ-1, scope=file)"),
    ]
    INVALID: ClassVar[List[Union[str, Invalid]]] = [
        Invalid("# show.", expected_replacement="# Show."),
        Invalid(
            "# Fenced code block (tilde)",
            expected_replacement="# Fenced code block (tilde).",
        ),
        Invalid(
            "# a comment that starts with a lowercase letter.",
            expected_replacement=(
                "# A comment that starts with a lowercase letter."
            ),
        ),
        Invalid(
            "# A comment without a dot",
            expected_replacement="# A comment without a dot.",
        ),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.comments_so_far: List[Tuple[int, int, Comment]] = []

    def leave_Module(self, original_node: "Module") -> None:  # noqa: ARG002
        self.comments_so_far.sort(key=lambda x: x[0])

        current_line, current_column = -1, -1
        for comment_index_, (
            comment_line_,
            comment_column_,
            comment_,
        ) in enumerate(self.comments_so_far):
            if (
                comment_column_ != current_column
                or comment_line_ != (current_line + 1)
            ) and should_check_string(comment_.value):
                first_index = find_first_significant_char_index(comment_.value)
                if (
                    first_index is not None
                    and comment_.value[first_index].islower()
                    and not starts_with_code_word(comment_.value, first_index)
                ):
                    patched_node_value = (
                        comment_.value[:first_index]
                        + comment_.value[first_index].upper()
                        + comment_.value[first_index + 1 :]
                    )
                    patched_comment = Comment(patched_node_value)
                    self.report(
                        comment_,
                        (
                            "The comments first sentence must start with "
                            "a capital letter."
                        ),
                        replacement=patched_comment,
                    )
                if comment_index_ > 0:
                    last_comment = self.comments_so_far[comment_index_ - 1][2]
                    self._patch_last_comment_sentence_if_needed(last_comment)

            current_column = comment_column_
            current_line = comment_line_

        if len(self.comments_so_far) > 0:
            self._patch_last_comment_sentence_if_needed(
                self.comments_so_far[-1][2]
            )

    def visit_Comment(self, node: "Comment") -> Optional[bool]:
        position = self.get_metadata(PositionProvider, node)
        line = position.start.line
        column = position.start.column
        self.comments_so_far.append((line, column, node))

    def _patch_last_comment_sentence_if_needed(self, comment: Comment) -> None:
        last_index = find_last_significant_char_index(comment.value)
        if (
            last_index is not None
            and should_check_string(comment.value)
            and not is_separator_line(comment.value)
            and not is_indented_line(comment.value)
            and (
                comment.value[last_index]
                not in (
                    ".",
                    ",",
                    ";",
                    ":",
                    "?",
                    "!",
                    ")",
                    "]",
                    "}",
                    '"',
                )
                or ends_with_closing_parenthesis_without_dot(comment.value)
            )
        ):
            patched_node_value = (
                comment.value[:last_index]
                + comment.value[last_index]
                + "."
                + comment.value[last_index + 1 :]
            )
            self.report(
                comment,
                ("The comment's last sentence must end with a dot."),
                replacement=Comment(patched_node_value),
            )
