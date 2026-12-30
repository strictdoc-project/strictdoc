"""
Count the values of the SingleChoice fields per document.

@relation(SDOC-SRS-219, scope=file)
"""

from typing import Dict, List, Optional

from strictdoc.core.document_type import DocumentType
from strictdoc.core.traceability_index import TraceabilityIndex
from strictdoc.features.choice_statistics.models import (
    ChoiceFieldStatistics,
    ChoiceStatisticsRow,
)
from strictdoc.formats.sdoc.models.document import SDocDocument
from strictdoc.formats.sdoc.models.document_grammar import DocumentGrammar
from strictdoc.formats.sdoc.models.grammar_element import (
    GrammarElement,
    GrammarElementFieldSingleChoice,
)
from strictdoc.formats.sdoc.models.node import SDocNode


class ChoiceStatisticsGenerator:
    @staticmethod
    def generate(
        traceability_index: TraceabilityIndex,
    ) -> List[ChoiceFieldStatistics]:
        """
        Return one statistics table per SingleChoice field name.

        Each table has one row per document that contains at least one node
        whose grammar element has the field. The nodes of included documents
        count for the including document.
        """

        statistics_by_field_name: Dict[str, ChoiceFieldStatistics] = {}

        for document_ in traceability_index.document_tree.document_list:
            if document_.document_is_included():
                continue

            rows_by_field_name: Dict[str, ChoiceStatisticsRow] = {}

            document_iterator = traceability_index.get_document_iterator(
                document_
            )
            for node_, _ in document_iterator.all_content(print_fragments=True):
                if not isinstance(node_, SDocNode):
                    continue

                element = ChoiceStatisticsGenerator._get_grammar_element(node_)
                if element is None:
                    continue

                for field_ in element.fields:
                    if not isinstance(field_, GrammarElementFieldSingleChoice):
                        continue

                    field_statistics = statistics_by_field_name.get(
                        field_.title
                    )
                    if field_statistics is None:
                        field_statistics = ChoiceFieldStatistics(
                            field_name=field_.title,
                            field_human_title=field_.get_field_human_name(),
                        )
                        statistics_by_field_name[field_.title] = (
                            field_statistics
                        )
                    field_statistics.add_options(field_.options)
                    field_statistics.add_element_tag(element.tag)

                    row = rows_by_field_name.get(field_.title)
                    if row is None:
                        row = ChoiceStatisticsRow(
                            document_title=document_.reserved_title,
                            document_link=(
                                ChoiceStatisticsGenerator._get_document_link(
                                    document_
                                )
                            ),
                        )
                        rows_by_field_name[field_.title] = row
                        field_statistics.rows.append(row)

                    value: Optional[str] = node_.get_meta_field_value_by_title(
                        field_.title
                    )
                    if value is not None and len(value) == 0:
                        value = None
                    if value is not None:
                        # A value outside of the options gets its own column
                        # instead of being dropped silently.
                        field_statistics.add_options([value])
                    row.add_value(value)

        return list(statistics_by_field_name.values())

    @staticmethod
    def _get_grammar_element(node: SDocNode) -> Optional[GrammarElement]:
        document = node.get_document()
        if document is None or document.grammar is None:
            return None
        grammar = document.grammar
        assert isinstance(grammar, DocumentGrammar), grammar
        return grammar.elements_by_type.get(node.node_type)

    @staticmethod
    def _get_document_link(document: SDocDocument) -> Optional[str]:
        if document.meta is None:
            return None
        return document.meta.get_html_link(DocumentType.DOCUMENT, 0)
