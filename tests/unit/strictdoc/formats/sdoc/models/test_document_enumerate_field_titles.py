from typing import List

from strictdoc.formats.sdoc.models.document import SDocDocument
from strictdoc.formats.sdoc.models.document_grammar import (
    DocumentGrammar,
    GrammarElement,
    GrammarElementFieldString,
)


def _make_field(title: str) -> GrammarElementFieldString:
    return GrammarElementFieldString(
        parent=None,
        title=title,
        human_title=None,
        required="False",
    )


def _make_element(tag: str, field_titles: List[str]) -> GrammarElement:
    return GrammarElement(
        parent=None,
        tag=tag,
        property_is_composite="",
        property_prefix="",
        property_view_style="",
        fields=[_make_field(title_) for title_ in field_titles],
        relations=[],
    )


def _make_document_with_elements(
    elements: List[GrammarElement],
) -> SDocDocument:
    document = SDocDocument(
        mid=None,
        title="Test",
        config=None,
        view=None,
        grammar=None,
        section_contents=[],
    )
    grammar = DocumentGrammar(
        parent=document,
        elements=elements,
    )
    document.grammar = grammar
    return document


def test_enumerate_table_meta_field_titles_single_element() -> None:
    element = _make_element(
        "REQUIREMENT",
        ["UID", "SEVERITY", "TITLE", "STATEMENT"],
    )
    document = _make_document_with_elements([element])

    result = list(document.enumerate_table_meta_field_titles())

    assert result == ["UID", "SEVERITY"]


def test_enumerate_table_meta_field_titles_multiple_elements_no_duplicates() -> (
    None
):
    element_a = _make_element(
        "REQUIREMENT",
        ["UID", "SEVERITY", "TITLE", "STATEMENT"],
    )
    element_b = _make_element(
        "CUSTOM",
        ["UID", "PRIORITY", "TITLE", "STATEMENT"],
    )
    document = _make_document_with_elements([element_a, element_b])

    result = list(document.enumerate_table_meta_field_titles())

    assert result == ["UID", "SEVERITY", "PRIORITY"]


def test_enumerate_table_meta_field_titles_multiple_elements_with_common_fields() -> (
    None
):
    element_a = _make_element(
        "REQUIREMENT",
        ["UID", "SEVERITY", "TITLE", "STATEMENT"],
    )
    element_b = _make_element(
        "CUSTOM",
        ["UID", "SEVERITY", "PRIORITY", "TITLE", "STATEMENT"],
    )
    document = _make_document_with_elements([element_a, element_b])

    result = list(document.enumerate_table_meta_field_titles())

    assert result == ["UID", "SEVERITY", "PRIORITY"]


def test_enumerate_table_non_reserved_content_field_titles_single_element() -> (
    None
):
    element = _make_element(
        "REQUIREMENT",
        ["UID", "TITLE", "STATEMENT", "NOTE"],
    )
    document = _make_document_with_elements([element])

    result = list(document.enumerate_table_non_reserved_content_field_titles())

    assert result == ["NOTE"]


def test_enumerate_table_non_reserved_content_field_titles_multiple_elements_no_duplicates() -> (
    None
):
    element_a = _make_element(
        "REQUIREMENT",
        ["UID", "TITLE", "STATEMENT", "NOTE"],
    )
    element_b = _make_element(
        "CUSTOM",
        ["UID", "TITLE", "STATEMENT", "IMPACT"],
    )
    document = _make_document_with_elements([element_a, element_b])

    result = list(document.enumerate_table_non_reserved_content_field_titles())

    assert result == ["NOTE", "IMPACT"]


def test_enumerate_table_non_reserved_content_field_titles_multiple_elements_with_common_fields() -> (
    None
):
    element_a = _make_element(
        "REQUIREMENT",
        ["UID", "TITLE", "STATEMENT", "NOTE"],
    )
    element_b = _make_element(
        "CUSTOM",
        ["UID", "TITLE", "STATEMENT", "NOTE", "IMPACT"],
    )
    document = _make_document_with_elements([element_a, element_b])

    result = list(document.enumerate_table_non_reserved_content_field_titles())

    assert result == ["NOTE", "IMPACT"]
