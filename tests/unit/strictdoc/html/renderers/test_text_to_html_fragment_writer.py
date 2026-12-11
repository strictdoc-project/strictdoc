from strictdoc.html.renderers.text_to_html_writer import TextToHtmlWriter


def test_write_anchor_link() -> None:
    result = TextToHtmlWriter.write_anchor_link(
        "REQ-001", "../requirements/REQ-001.html#REQ-001"
    )
    assert (
        result
        == '<a href="../requirements/REQ-001.html#REQ-001">🔗&nbsp;REQ-001</a>'
    )


def test_01_escapes_html_tags() -> None:
    text_input = """
<a href="url">link</a>
""".strip()

    html_output = TextToHtmlWriter.write(text_input)
    assert html_output == "&lt;a href=&#34;url&#34;&gt;link&lt;/a&gt;"


def test_02_replaces_newlines_with_br() -> None:
    text_input = """
Line1
Line2
""".lstrip()

    html_output = TextToHtmlWriter.write(text_input)
    assert html_output == "Line1<br/>\nLine2<br/>\n"
