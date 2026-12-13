import re
from typing import Callable, List, Match, Optional

REGEX_TRAILING_WHITESPACE_SINGLELINE = re.compile(r"\s{2,}")

# Match the spaces at the end of a line, before the newline.
#
# The lookbehind (?<! ) makes the regex start a match only at the first space
# of a run of spaces. Without the lookbehind, the pattern " +\n" is slow on a
# long run of spaces without a newline: the regex engine starts a match at
# each space of the run, reads to the end of the run, and fails. For n spaces,
# the engine needs about n * n / 2 steps, and a form field with a few hundred
# thousand spaces blocks the server for minutes. With the lookbehind, each run
# of spaces costs one attempt, so the time grows linearly with the length of
# the field. The result of the substitution does not change.
REGEX_TRAILING_WHITESPACE_MULTILINE = re.compile(r"(?<! ) +\n")

UTF8_BOM = "\ufeff"


# WIP: Check if this is used.
def escape(string: str) -> str:
    return string.encode("unicode_escape").decode("utf-8")


# WIP: Check if this is used.
def unescape(string: str) -> str:
    return string.encode("utf-8").decode("unicode_escape")


def sanitize_html_form_field(field: str, multiline: bool) -> str:
    r"""
    Sanitize a value of an HTML form field.

    The function strips the leading and trailing whitespace and removes all
    occurrences of CRLF and LF characters from the string.

    StrictDoc frontend code sends HTML forms with "enctype"
    "application/x-www-form-urlencoded". When constructed with Turbo or JS,
    the form field values contain either CRLF (\r\n) or LF (\n) depending on
    whether the form is created with URLSearchParams or FormData.

    While rather Windows-specific these days, the CRLF characters come from the
    specification RFC 7578 (Multipart Form Data).

    Example (multipart "comment" field):

    ------WebKitFormBoundary7MA4YWxkTrZu0gW
    Content-Disposition: form-data; name="comment"

    hello\r\nworld\r\n
    ------WebKitFormBoundary7MA4YWxkTrZu0gW--
    """

    assert isinstance(field, str)
    sanitized_field: str = field.strip()
    if multiline:
        sanitized_field = sanitized_field.replace("\r\n", "\n").replace(
            "\r", "\n"
        )
        return REGEX_TRAILING_WHITESPACE_MULTILINE.sub("\n", sanitized_field)
    sanitized_field = sanitized_field.replace("\r", "").replace("\n", "")
    return REGEX_TRAILING_WHITESPACE_SINGLELINE.sub(" ", sanitized_field)


def is_uppercase_underscore_string(string: str) -> bool:
    first_word = r"[A-Z][A-Z0-9]*"
    other_word = r"[A-Z0-9]+"
    pattern = re.compile(rf"^{first_word}(_{other_word})*$")
    return pattern.match(string) is not None


def is_safe_alphanumeric_string(string: str) -> bool:
    """
    Check that a string is a safe relative path, for example docs/doc.sdoc.

    The path consists of segments of letters, digits, underscores and dots,
    separated by slashes or backslashes.

    A segment that consists only of dots, for example ".." or ".", is not
    allowed. The regex alone accepts such segments because a segment can
    contain dots. A path with a ".." segment points outside of the folder it
    is relative to: for example, the web server would create the document
    "../outside.sdoc" outside of the project folder.
    """
    pattern = re.compile(r"^[\w.]+([/\\][\w.]+?)*$")
    if pattern.match(string) is None:
        return False
    return all(
        segment_.strip(".") != "" for segment_ in re.split(r"[/\\]", string)
    )


def create_safe_acronym(string: str) -> str:
    words = re.split(r"[\W+]", string)
    acronym = ""
    for word in words:
        if len(word) == 0:
            continue
        if word[0].isalpha():
            acronym += word[0].upper()
    return acronym


def create_safe_title_string(string: str) -> str:
    return re.sub(r"[^\w0-9]+", "-", string).rstrip("-")


def extract_last_numeric_part(string: str) -> str:
    regex_match = re.match(".*?([0-9]+)$", string)
    if regex_match is not None:
        return regex_match.group(1)
    msg = f"Cannot extract the numeric part of UID: {string}"
    raise ValueError(msg)


def extract_numeric_uid_prefix_part(string: str) -> Optional[str]:
    regex_match = re.match(r"^([A-Za-z].*?\D)[0-9]+$", string)
    if regex_match is not None:
        return regex_match.group(1)
    return None


def create_safe_requirement_tag_string(string: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", string).rstrip("_").upper()


def create_safe_document_file_name(string: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", string).rstrip("_")


def ensure_newline(text: str) -> str:
    return text.rstrip() + "\n"


def interpolate_at_pattern_lazy(
    template: str, value_resolver: Callable[[str], str]
) -> str:
    pattern = r"@(\w+)"

    def replace_variable(match: Match[str]) -> str:
        variable_name = match.group(1)
        return value_resolver(variable_name)

    return re.sub(pattern, replace_variable, template)


def tokenize(text: str) -> List[str]:
    text = text.lower()

    pattern = r"[a-z0-9]+(?:[-_./][a-z0-9]+)*"
    return re.findall(pattern, text)


def strip_bom(s: str) -> str:
    # U+FEFF is the BOM character when in str form.
    return s.lstrip(UTF8_BOM)


_PROTECTED_INLINE_RE = re.compile(
    r"\[(LINK|ANCHOR):[^\]]*\]"  # StrictDoc [LINK: UID] and [ANCHOR: UID]
    r"|`[^`]+<[^>]+>`_{1,2}"  # RST hyperlink: `text <url>`_ or `text <url>`__.
    r"|\[[^\]]+\]\([^)]+\)"  # Markdown inline link: [text](url).
)


def _protect_inline(text: str) -> str:
    def _protect(m: "re.Match[str]") -> str:
        return str(m.group(0)).replace(" ", "\x00").replace("-", "\x01")

    return _PROTECTED_INLINE_RE.sub(_protect, text)


def _restore_inline(text: str) -> str:
    return text.replace("\x00", " ").replace("\x01", "-")
