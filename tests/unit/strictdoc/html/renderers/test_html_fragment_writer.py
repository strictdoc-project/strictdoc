from strictdoc.html.renderers.html_fragment_writer import (
    HTMLFragmentWriter,
)


def test_write_anchor_link() -> None:
    result = HTMLFragmentWriter.write_anchor_link(
        "REQ-001", "../requirements/REQ-001.html#REQ-001"
    )
    assert (
        result
        == '<a href="../requirements/REQ-001.html#REQ-001">🔗&nbsp;REQ-001</a>'
    )


def test_write_anchor_link_without_icon() -> None:
    result = HTMLFragmentWriter.write_anchor_link(
        "units", "../glossary.html#unit", with_icon=False
    )
    assert result == '<a href="../glossary.html#unit">units</a>'


def test_write_anchor_link_escapes_the_title_and_the_href() -> None:
    # A node title is plain text. Characters such as < and & must show as
    # text and must not break the HTML of the link.
    result = HTMLFragmentWriter.write_anchor_link(
        'A <B> & "C"', 'doc.html#a"b', with_icon=False
    )
    assert result == (
        '<a href="doc.html#a&quot;b">A &lt;B&gt; &amp; &quot;C&quot;</a>'
    )
