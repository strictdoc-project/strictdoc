from typing import TYPE_CHECKING, List, Union

from strictdoc.core.document_iterator import SDocDocumentIterator
from strictdoc.core.traceability_index import TraceabilityIndex
from strictdoc.core.validation_error import (
    MultipleValidationErrorAsList,
    SingleValidationError,
)
from strictdoc.formats.sdoc.models.document import SDocDocument
from strictdoc.formats.sdoc.models.node import SDocNode
from strictdoc.helpers.cast import assert_cast

if TYPE_CHECKING:
    from strictdoc.formats.sdoc.models.anchor import Anchor
    from strictdoc.formats.sdoc.models.model import (
        SDocDocumentIF,
        SDocNodeIF,
    )


class DeleteRequirementCommand:
    def __init__(
        self,
        requirement: SDocNode,
        traceability_index: TraceabilityIndex,
    ) -> None:
        self.requirement: SDocNode = requirement
        self.traceability_index: TraceabilityIndex = traceability_index

    def validate(self) -> None:
        errors: List[str] = []
        document: SDocDocument = assert_cast(
            self.requirement.get_document(), SDocDocument
        )
        document_iterator = SDocDocumentIterator(document=document)
        for document_node_, _ in document_iterator.all_node_content(
            self.requirement,
            print_fragments=True,
            # FIXME: update_levels is a hack. See all_node_content().
            update_levels=False,
        ):
            if not isinstance(document_node_, SDocNode):
                continue
            nodes_with_incoming_links: List[Union[SDocNode, Anchor]] = [
                document_node_,
                *document_node_.get_anchors(),
            ]
            for node_ in nodes_with_incoming_links:
                try:
                    self.traceability_index.validate_can_remove_node(node=node_)
                except SingleValidationError as exception_:
                    errors.append(exception_.args[0])
        if len(errors) > 0:
            msg = "NOT_RELEVANT"
            raise MultipleValidationErrorAsList(msg, errors)

    def perform(self) -> None:
        self.validate()

        self.traceability_index.delete_requirement(self.requirement)

        requirement_parent: Union[SDocDocumentIF, SDocNodeIF] = (
            self.requirement.parent
        )

        requirement_parent.section_contents.remove(self.requirement)

        self.traceability_index.update_last_updated()
