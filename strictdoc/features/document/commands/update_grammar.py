"""
@relation(SDOC-SRS-56, scope=file)
"""

from typing import Dict, List

from strictdoc.core.traceability_index import (
    TraceabilityIndex,
)
from strictdoc.features.document.form_objects.grammar_form_object import (
    GrammarFormObject,
)
from strictdoc.formats.sdoc.models.document import SDocDocument
from strictdoc.formats.sdoc.models.document_grammar import (
    DocumentGrammar,
)
from strictdoc.formats.sdoc.models.grammar_element import GrammarElement


class UpdateGrammarCommand:
    def __init__(
        self,
        *,
        form_object: GrammarFormObject,
        document: SDocDocument,
        traceability_index: TraceabilityIndex,
    ) -> None:
        self.form_object: GrammarFormObject = form_object
        self.document: SDocDocument = document
        self.traceability_index: TraceabilityIndex = traceability_index

    def perform(self) -> bool:
        form_object: GrammarFormObject = self.form_object
        document: SDocDocument = self.document

        form_element_names = map(
            lambda field_: field_.field_name, form_object.fields
        )

        map_existing_elements_by_name: Dict[str, GrammarElement] = {}
        assert document.grammar is not None
        for grammar_element_ in document.grammar.elements:
            map_existing_elements_by_name[grammar_element_.tag] = (
                grammar_element_
            )

        updated_grammar_elements: List[GrammarElement] = []
        for form_element_name_ in form_element_names:
            if form_element_name_ in map_existing_elements_by_name:
                updated_grammar_elements.append(
                    map_existing_elements_by_name[form_element_name_]
                )
            else:
                updated_grammar_elements.append(
                    GrammarElement.create_default(
                        form_element_name_,
                        enable_mid=document.config.enable_mid is True,
                    )
                )

        new_grammar = DocumentGrammar(
            parent=document, elements=updated_grammar_elements
        )
        document.grammar = new_grammar

        return True
