import time

from strictdoc.helpers.string import (
    interpolate_at_pattern_lazy,
    is_safe_alphanumeric_string,
    sanitize_html_form_field,
)


def test_sanitize_00_does_nothing_on_empty_string() -> None:
    field = ""
    sanitized_field = sanitize_html_form_field(field, multiline=False)
    assert sanitized_field == ""

    sanitized_field = sanitize_html_form_field(field, multiline=True)
    assert sanitized_field == ""


def test_sanitize_01_trims_all_fields_in_initializer_spaces() -> None:
    field = """
        Hello world!        
    """  # noqa: W291
    sanitized_field = sanitize_html_form_field(field, multiline=False)
    assert sanitized_field == "Hello world!"

    sanitized_field = sanitize_html_form_field(field, multiline=True)
    assert sanitized_field == "Hello world!"


def test_sanitize_02_trims_all_fields_in_initializer_newlines() -> None:
    field = """
        \n\n    Hello world!   \n\n     
    """  # noqa: W291
    sanitized_field = sanitize_html_form_field(field, multiline=False)
    assert sanitized_field == "Hello world!"

    sanitized_field = sanitize_html_form_field(field, multiline=True)
    assert sanitized_field == "Hello world!"


def test_sanitize_04_single_line_removes_all_newlines() -> None:
    field = """
        Hello world!        
        Hello world!
        Hello world!
    """  # noqa: W291
    sanitized_field = sanitize_html_form_field(field, multiline=False)
    assert sanitized_field == "Hello world! Hello world! Hello world!"


def test_sanitize_10_removes_all_trailing_whitespace_in_initializer() -> None:
    # Section statement below contains newlines:
    field = """
Hello world!    

Hello world!    

Hello world!    
    """  # noqa: W291
    sanitized_field = sanitize_html_form_field(field, multiline=True)
    assert sanitized_field == "Hello world!\n\nHello world!\n\nHello world!"


def test_sanitize_11_keeps_spaces_inside_and_at_the_start_of_lines() -> None:
    field = "Hello  world!   \n  Indented line \nLast line"
    sanitized_field = sanitize_html_form_field(field, multiline=True)
    assert sanitized_field == "Hello  world!\n  Indented line\nLast line"


def test_sanitize_12_long_run_of_spaces_takes_linear_time() -> None:
    # A long run of spaces without a newline made the old regex " +\n" take
    # quadratic time: about 5 seconds for 100 000 spaces. The current regex
    # takes a few milliseconds. The time limit is generous so that a slow CI
    # machine does not fail the test.
    field = "a" + " " * 100_000 + "b"

    time_start = time.perf_counter()
    sanitized_field = sanitize_html_form_field(field, multiline=True)
    time_spent = time.perf_counter() - time_start

    assert sanitized_field == field
    assert time_spent < 1.0


def test_is_safe_alphanumeric_string() -> None:
    assert is_safe_alphanumeric_string("") is False
    assert is_safe_alphanumeric_string("/") is False
    assert is_safe_alphanumeric_string("/document.sdoc") is False
    assert is_safe_alphanumeric_string("doc#%ument.sdoc") is False

    assert is_safe_alphanumeric_string("document") is True
    assert is_safe_alphanumeric_string("document.sdoc") is True
    assert is_safe_alphanumeric_string("document.ext.sdoc") is True
    assert is_safe_alphanumeric_string("docs/document.ext.sdoc") is True
    assert is_safe_alphanumeric_string("docs/docs2/document.sdoc") is True
    assert is_safe_alphanumeric_string("docs/document1.sdoc") is True
    assert is_safe_alphanumeric_string("docs\\document.sdoc") is True
    assert is_safe_alphanumeric_string(".hidden.sdoc") is True
    assert is_safe_alphanumeric_string("docs/doc..sdoc") is True


def test_is_safe_alphanumeric_string_rejects_dot_segments() -> None:
    # A path with a ".." segment points outside of the folder it is relative
    # to. A segment of only dots is never a document or a folder name.
    assert is_safe_alphanumeric_string("..") is False
    assert is_safe_alphanumeric_string("../outside.sdoc") is False
    assert is_safe_alphanumeric_string("../../outside.sdoc") is False
    assert is_safe_alphanumeric_string("docs/../../outside.sdoc") is False
    assert is_safe_alphanumeric_string("docs\\..\\outside.sdoc") is False
    assert is_safe_alphanumeric_string("./document.sdoc") is False
    assert is_safe_alphanumeric_string("docs/./document.sdoc") is False
    assert is_safe_alphanumeric_string(".../document.sdoc") is False


def test_interpolate_at_pattern_lazy() -> None:
    def resolver(variable_name: str) -> str:
        replacements = {"GIT_VERSION": "abcd123", "GIT_BRANCH": "main"}
        return replacements[variable_name]

    result = interpolate_at_pattern_lazy("@GIT_VERSION, @GIT_BRANCH", resolver)
    assert result == "abcd123, main"

    result = interpolate_at_pattern_lazy("foo, bar", resolver)
    assert result == "foo, bar"
