"""
@relation(SDOC-SRS-55, scope=file)
"""

import re
from collections import defaultdict
from enum import Enum
from typing import Dict, Iterator, List, Optional, Set, Tuple, Union

from starlette.datastructures import FormData

from strictdoc.core.constants import GraphLinkType
from strictdoc.core.graph.abstract_bucket import ALL_EDGES
from strictdoc.core.project_config import ProjectConfig
from strictdoc.core.traceability_index import (
    TraceabilityIndex,
)
from strictdoc.core.tree_cycle_detector import SingleShotTreeCycleDetector
from strictdoc.features.document.form_objects.error_object import ErrorObject
from strictdoc.formats.markdown.markdown_to_html_fragment_writer import (
    MarkdownToHtmlFragmentWriter,
)
from strictdoc.formats.rst.rst_to_html_fragment_writer import (
    RstToHtmlFragmentWriter,
)
from strictdoc.formats.sdoc.constants import SDocMarkup
from strictdoc.formats.sdoc.errors.document_tree_error import DocumentTreeError
from strictdoc.formats.sdoc.models.document import SDocDocument
from strictdoc.formats.sdoc.models.document_grammar import (
    DocumentGrammar,
)
from strictdoc.formats.sdoc.models.grammar_element import (
    GrammarElement,
    GrammarElementField,
    GrammarElementFieldMultipleChoice,
    GrammarElementFieldSingleChoice,
    RequirementFieldType,
)
from strictdoc.formats.sdoc.models.inline_link import InlineLink
from strictdoc.formats.sdoc.models.node import SDocNode, SDocNodeField
from strictdoc.formats.sdoc.models.reference import (
    ChildReqReference,
    FileEntry,
    FileReference,
    ParentReqReference,
    Reference,
)
from strictdoc.helpers.auto_described import auto_described
from strictdoc.helpers.cast import assert_cast
from strictdoc.helpers.form_data import ParsedFormData, parse_form_data
from strictdoc.helpers.mid import MID
from strictdoc.helpers.string import sanitize_html_form_field


class RequirementFormFieldType(str, Enum):
    SINGLELINE = "SINGLELINE"
    MULTILINE = "MULTILINE"


def deduplicate_comma_separated_value(value: str) -> str:
    """
    MultipleChoice/Tag field values are a comma-separated set. Existing
    documents can already contain duplicate entries (hand-edited, or
    created before the autocomplete duplicate-prevention fix). Remove the
    duplicates here, case-insensitively, keeping the order and casing of
    the first occurrence.
    """
    seen: Set[str] = set()
    deduplicated_parts: List[str] = []
    for raw_part in value.split(","):
        part = raw_part.strip()
        if not part:
            continue
        key = part.lower()
        if key in seen:
            continue
        seen.add(key)
        deduplicated_parts.append(part)
    return ", ".join(deduplicated_parts)


@auto_described
class RequirementFormField:
    def __init__(
        self,
        *,
        field_mid: str,
        field_name: str,
        field_type: RequirementFormFieldType,
        field_value: str,
        field_gef_type: str = RequirementFieldType.STRING,
        is_editable: bool = True,
    ) -> None:
        assert isinstance(field_value, str)
        self.field_mid: str = field_mid
        self.field_name: str = field_name
        self.field_value: str = field_value
        self.field_type = field_type
        self.field_gef_type: str = field_gef_type
        self.is_editable = is_editable

    def is_multiline(self) -> bool:
        return self.field_type == RequirementFormFieldType.MULTILINE

    def is_autocompletable(self) -> bool:
        return self.field_gef_type in (
            RequirementFieldType.SINGLE_CHOICE,
            RequirementFieldType.MULTIPLE_CHOICE,
            RequirementFieldType.TAG,
        )

    def is_multiplechoice(self) -> bool:
        return self.field_gef_type in (
            RequirementFieldType.MULTIPLE_CHOICE,
            RequirementFieldType.TAG,
        )

    def get_input_field_name(self) -> str:
        return f"requirement[fields][{self.field_mid}][value]"

    def get_input_field_type_name(self) -> str:
        return f"requirement[fields][{self.field_mid}][name]"

    @staticmethod
    def create_from_grammar_field(
        *,
        grammar_field: GrammarElementField,
        multiline: bool,
        value: str,
    ) -> "RequirementFormField":
        assert isinstance(value, str), (
            grammar_field,
            multiline,
            value,
        )
        if grammar_field.gef_type in (
            RequirementFieldType.STRING,
            RequirementFieldType.SINGLE_CHOICE,
            RequirementFieldType.MULTIPLE_CHOICE,
            RequirementFieldType.TAG,
        ):
            return RequirementFormField(
                field_mid=MID.create(),
                field_name=grammar_field.title,
                field_type=(
                    RequirementFormFieldType.MULTILINE
                    if multiline
                    else RequirementFormFieldType.SINGLELINE
                ),
                field_value=value,
                field_gef_type=grammar_field.gef_type,
            )
        raise NotImplementedError(grammar_field)

    @staticmethod
    def create_existing_from_grammar_field(
        grammar_field: GrammarElementField,
        multiline: bool,
        requirement_field: SDocNodeField,
    ) -> "RequirementFormField":
        if grammar_field.gef_type in (
            RequirementFieldType.STRING,
            RequirementFieldType.SINGLE_CHOICE,
            RequirementFieldType.MULTIPLE_CHOICE,
            RequirementFieldType.TAG,
        ):
            field_value = requirement_field.get_text_value()
            if grammar_field.gef_type in (
                RequirementFieldType.MULTIPLE_CHOICE,
                RequirementFieldType.TAG,
            ):
                # The document may already contain duplicate values (e.g.
                # hand-edited, or saved before the autocomplete
                # duplicate-prevention fix). Deduplicate when loading the
                # value into the edit form, so saving the form as-is
                # cleans up the document.
                field_value = deduplicate_comma_separated_value(field_value)
            return RequirementFormField(
                field_mid=MID.create(),
                field_name=grammar_field.title,
                field_type=(
                    RequirementFormFieldType.MULTILINE
                    if multiline
                    else RequirementFormFieldType.SINGLELINE
                ),
                field_value=field_value,
                field_gef_type=grammar_field.gef_type,
                is_editable=requirement_field.is_document_origin(),
            )
        raise NotImplementedError(grammar_field)


@auto_described
class RequirementReferenceFormField:
    class FieldType(str, Enum):
        PARENT = "Parent"
        CHILD = "Child"
        FILE = "File"

    def __init__(
        self,
        field_mid: str,
        field_type: FieldType,
        field_value: str,
        field_role: Optional[str],
        # True for relation rows added client-side (never saved to the document).
        # False (default) for rows that were already saved and loaded into the form.
        # Used to distinguish "silently discard if empty" vs. "raise error if empty".
        is_new: bool = False,
        # File relations only: optional "start, end" line range.
        field_line_range: str = "",
    ) -> None:
        assert isinstance(field_mid, str), field_mid
        assert isinstance(field_value, str), field_value
        self.field_mid: str = field_mid
        self.field_type = field_type
        self.field_value: str = field_value
        self.field_role: str = (
            field_role if field_role is not None and len(field_role) > 0 else ""
        )
        self.is_new: bool = is_new
        self.field_line_range: str = field_line_range
        self.validation_messages: List[str] = []

    def get_input_field_name(self) -> str:
        return "requirement_relation"

    def get_value_field_name(self) -> str:
        return f"requirement[relations][{self.field_mid}][value]"

    def get_type_field_name(self) -> str:
        return f"requirement[relations][{self.field_mid}][typerole]"

    def get_is_new_field_name(self) -> str:
        return f"requirement[relations][{self.field_mid}][is_new]"

    def get_line_range_field_name(self) -> str:
        return f"requirement[relations][{self.field_mid}][line_range]"


@auto_described
class RequirementFormObject(ErrorObject):
    """
    Class for managing node fields in the StrictDoc web editor.

    context_document_mid: The MID of the document where the requirement is edited.
                          Normally, this is the requirement's own document but can
                          also be the parent document if requirement's own document
                          is included to it.
    """

    def __init__(
        self,
        *,
        is_new: bool,
        element_type: str,
        revision: int,
        requirement_mid: str,
        document_mid: str,
        context_document_mid: str,
        fields: List[RequirementFormField],
        reference_fields: List[RequirementReferenceFormField],
        existing_requirement_uid: Optional[str],
        grammar: DocumentGrammar,
        # FIXME: Better name.
        relation_types: List[str],
        document_markup: str,
    ) -> None:
        super().__init__()
        assert isinstance(element_type, str), element_type
        assert isinstance(revision, int), revision

        self.is_new: bool = is_new
        self.element_type: str = element_type
        self.revision: int = revision
        self.requirement_mid: str = requirement_mid
        self.document_mid: str = document_mid
        self.context_document_mid: str = context_document_mid
        fields_dict: Dict[str, List[RequirementFormField]] = {}
        for field in fields:
            fields_dict.setdefault(field.field_name, []).append(field)

        self.fields: Dict[str, List[RequirementFormField]] = fields_dict
        self.reference_fields: List[RequirementReferenceFormField] = (
            reference_fields
        )
        self.existing_requirement_uid: Optional[str] = existing_requirement_uid
        self.grammar: DocumentGrammar = grammar
        self.relation_types: List[str] = relation_types
        # Set by validate() when a UID rename is rejected because the
        # requirement still has parent/child relations, so the template can
        # offer a button to restore existing_requirement_uid into the field.
        self.uid_rename_blocked_by_relations: bool = False
        self.document_markup: str = document_markup

    @staticmethod
    def create_from_request(
        *,
        is_new: bool,
        requirement_mid: str,
        request_form_data: FormData,
        document: SDocDocument,
        existing_requirement_uid: Optional[str],
    ) -> "RequirementFormObject":
        request_form_data_as_list = [
            (field_name, field_value)
            for field_name, field_value in request_form_data.multi_items()
        ]
        request_form_dict: ParsedFormData = assert_cast(
            parse_form_data(request_form_data_as_list), dict
        )
        requirement_fields = defaultdict(list)
        form_ref_fields: List[RequirementReferenceFormField] = []

        context_document_mid = assert_cast(
            request_form_dict["context_document_mid"], str
        )
        revision = assert_cast(request_form_dict["revision"], str)
        requirement_dict = assert_cast(request_form_dict["requirement"], dict)

        element_type = assert_cast(request_form_dict["element_type"], str)
        requirement_fields_dict = assert_cast(requirement_dict["fields"], dict)
        for _, field_dict in requirement_fields_dict.items():
            assert isinstance(field_dict, dict), type(field_dict)

            field_name = field_dict["name"]
            field_value = field_dict["value"]
            requirement_fields[field_name].append(field_value)

        # FIXME: defaulting to {}
        requirement_relations_dict = requirement_dict.get("relations", {})
        for relation_mid, relation_dict in requirement_relations_dict.items():
            relation_typerole = relation_dict.get("typerole", "File")
            relation_typerole_parts = relation_typerole.split(",")
            if len(relation_typerole_parts) == 2:
                relation_type = relation_typerole_parts[0]
                relation_role = relation_typerole_parts[1]
            elif len(relation_typerole_parts) == 1:
                relation_type = relation_typerole_parts[0]
                relation_role = None
            else:
                raise AssertionError("Must not reach here")  # pragma: no cover

            field_type = {
                "Parent": RequirementReferenceFormField.FieldType.PARENT,
                "Child": RequirementReferenceFormField.FieldType.CHILD,
                "File": RequirementReferenceFormField.FieldType.FILE,
            }[relation_type]

            relation_value = relation_dict["value"].strip()

            if len(relation_value) == 0:
                # is_new distinguishes two empty-UID cases:
                # - True: user added a row but left it blank → silently discard.
                # - False: user cleared the UID of an existing saved relation
                #          → keep the field so validate() can raise the error.
                is_new_relation = relation_dict.get("is_new", "false") == "true"
                if is_new_relation:
                    continue

            form_ref_fields.append(
                RequirementReferenceFormField(
                    field_mid=relation_mid,
                    field_type=field_type,
                    field_value=relation_value,
                    field_role=relation_role,
                    field_line_range=relation_dict.get("line_range", "").strip()
                    if relation_type == "File"
                    else "",
                )
            )

        assert document.grammar is not None
        grammar: DocumentGrammar = document.grammar
        element: GrammarElement = grammar.elements_by_type[element_type]
        form_fields: List[RequirementFormField] = []

        is_markdown_file = (
            document.meta is not None
            and document.meta.input_doc_full_path.lower().endswith(
                (".md", ".markdown")
            )
        )

        for field_idx, field_name in enumerate(element.field_titles):
            multiline = element.is_field_idx_multiline(field_idx)

            field = element.fields_map[field_name]

            if field_name not in requirement_fields:
                continue

            requirement_field_values = requirement_fields.get(field_name, [])
            for requirement_field_value in requirement_field_values:
                sanitized_field_value: str = sanitize_html_form_field(
                    requirement_field_value, multiline=multiline
                )
                # The Markdown reader rejects a file with two or more
                # consecutive empty lines outside code blocks and blockquotes.
                # Markdown renders such a run the same as one empty line, so
                # collapsing it here changes no output and lets the reader
                # parse the saved file.
                if multiline and is_markdown_file:
                    from strictdoc.formats.markdown.reader import (  # noqa: PLC0415
                        SDMarkdownReader,
                    )

                    sanitized_field_value = (
                        SDMarkdownReader.collapse_redundant_empty_lines(
                            sanitized_field_value
                        )
                    )
                form_field = RequirementFormField.create_from_grammar_field(
                    grammar_field=field,
                    multiline=multiline,
                    value=sanitized_field_value,
                )
                form_fields.append(form_field)

        form_object = RequirementFormObject(
            is_new=is_new,
            element_type=element_type,
            revision=int(revision),
            requirement_mid=requirement_mid,
            document_mid=document.reserved_mid,
            context_document_mid=context_document_mid,
            fields=form_fields,
            reference_fields=form_ref_fields,
            existing_requirement_uid=existing_requirement_uid,
            grammar=grammar,
            relation_types=element.get_relation_types(),
            document_markup=document.config.markup or SDocMarkup.RST,
        )
        return form_object

    @staticmethod
    def create_new(
        *,
        document: SDocDocument,
        context_document_mid: str,
        next_uid: Optional[str],
        element_type: str,
    ) -> "RequirementFormObject":
        """
        Create a new node form object.

        For now, the next_uid cannot be non-None for TEXT nodes. This will likely
        change in the future.
        """

        assert document.grammar is not None

        new_requirement_mid: MID = MID.create()

        grammar: DocumentGrammar = document.grammar
        element: GrammarElement = grammar.elements_by_type[element_type]

        form_fields: List[RequirementFormField] = []

        for field_idx, field_name in enumerate(element.field_titles):
            field = element.fields_map[field_name]
            multiline = element.is_field_idx_multiline(field_idx)
            form_field: RequirementFormField = (
                RequirementFormField.create_from_grammar_field(
                    grammar_field=field,
                    multiline=multiline,
                    value="",
                )
            )
            form_fields.append(form_field)
            if form_field.field_name == "UID" and next_uid is not None:
                form_field.field_value = next_uid
            elif form_field.field_name == "MID" and (
                document.config.enable_mid
                or (
                    "MID" in element.fields_map
                    and document.meta is not None
                    and document.meta.input_doc_full_path.lower().endswith(
                        (".md", ".markdown")
                    )
                )
            ):
                form_field.field_value = new_requirement_mid.get_string_value()

        return RequirementFormObject(
            is_new=True,
            element_type=element_type,
            revision=0,
            requirement_mid=new_requirement_mid,
            document_mid=document.reserved_mid,
            context_document_mid=context_document_mid,
            fields=form_fields,
            reference_fields=[],
            existing_requirement_uid=None,
            grammar=grammar,
            relation_types=element.get_relation_types(),
            document_markup=document.config.markup or SDocMarkup.RST,
        )

    @staticmethod
    def create_from_requirement(
        *,
        requirement: SDocNode,
        revision: int,
        context_document_mid: str,
    ) -> "RequirementFormObject":
        assert isinstance(requirement, SDocNode)
        document: SDocDocument = assert_cast(
            requirement.get_document(), SDocDocument
        )
        assert document.grammar is not None
        grammar: DocumentGrammar = document.grammar
        element: GrammarElement = grammar.elements_by_type[
            requirement.node_type
        ]

        grammar_element_relations = element.get_relation_types()

        form_fields: List[RequirementFormField] = []
        form_refs_fields: List[RequirementReferenceFormField] = []

        for field_idx, field_name in enumerate(element.field_titles):
            multiline = element.is_field_idx_multiline(field_idx)

            # Handle all other fields in a general way.
            field = element.fields_map[field_name]

            if field_name in requirement.ordered_fields_lookup:
                for requirement_field in requirement.ordered_fields_lookup[
                    field_name
                ]:
                    form_field = (
                        RequirementFormField.create_existing_from_grammar_field(
                            field,
                            multiline=multiline,
                            requirement_field=requirement_field,
                        )
                    )
                    form_fields.append(form_field)
            else:
                form_field = RequirementFormField.create_from_grammar_field(
                    grammar_field=field,
                    multiline=multiline,
                    value="",
                )
                form_fields.append(form_field)

        for reference_value in requirement.relations:
            if isinstance(reference_value, ParentReqReference):
                parent_reference: ParentReqReference = reference_value
                form_ref_field = RequirementReferenceFormField(
                    field_mid=parent_reference.mid,
                    field_type=RequirementReferenceFormField.FieldType.PARENT,
                    field_value=parent_reference.ref_uid,
                    field_role=parent_reference.role,
                )
                form_refs_fields.append(form_ref_field)
            elif isinstance(reference_value, ChildReqReference):
                child_req_reference: ChildReqReference = reference_value
                form_ref_field = RequirementReferenceFormField(
                    field_mid=child_req_reference.mid,
                    field_type=RequirementReferenceFormField.FieldType.CHILD,
                    field_value=child_req_reference.ref_uid,
                    field_role=child_req_reference.role,
                )
                form_refs_fields.append(form_ref_field)
            elif isinstance(reference_value, FileReference):
                child_file_reference: FileReference = reference_value
                form_ref_field = RequirementReferenceFormField(
                    field_mid=child_file_reference.mid,
                    field_type=RequirementReferenceFormField.FieldType.FILE,
                    field_value=child_file_reference.get_posix_path(),
                    field_role=child_file_reference.role,
                    field_line_range=child_file_reference.g_file_entry.g_line_range
                    or "",
                )
                form_refs_fields.append(form_ref_field)
        return RequirementFormObject(
            is_new=False,
            element_type=requirement.node_type,
            revision=revision,
            requirement_mid=requirement.reserved_mid,
            document_mid=document.reserved_mid,
            context_document_mid=context_document_mid,
            fields=form_fields,
            reference_fields=form_refs_fields,
            existing_requirement_uid=requirement.reserved_uid,
            grammar=grammar,
            relation_types=grammar_element_relations,
            document_markup=document.config.markup or SDocMarkup.RST,
        )

    @staticmethod
    def clone_from_requirement(
        *, requirement: SDocNode, context_document_mid: str, clone_uid: str
    ) -> "RequirementFormObject":
        assert isinstance(requirement, SDocNode), requirement

        document = assert_cast(requirement.get_document(), SDocDocument)

        form_object: RequirementFormObject = (
            RequirementFormObject.create_from_requirement(
                requirement=requirement,
                revision=0,
                context_document_mid=context_document_mid,
            )
        )
        grammar = document.grammar
        assert grammar is not None
        grammar_element = grammar.elements_by_type[requirement.node_type]
        form_object.requirement_mid = MID.create()
        for field_name, fields_ in form_object.fields.items():
            field: RequirementFormField
            if field_name == "UID":
                field = fields_[0]
                field.field_value = clone_uid
            elif field_name == "MID" and (
                document.config.enable_mid
                or (
                    "MID" in grammar_element.fields_map
                    and document.meta is not None
                    and document.meta.input_doc_full_path.lower().endswith(
                        (".md", ".markdown")
                    )
                )
            ):
                field = fields_[0]
                field.field_value = (
                    form_object.requirement_mid.get_string_value()
                )

        return form_object

    def any_errors(self) -> bool:
        if super().any_errors():
            return True
        for reference_field in self.reference_fields:
            if len(reference_field.validation_messages) > 0:
                return True
        return False

    def get_requirement_relations(
        self, requirement: SDocNode
    ) -> List[Reference]:
        references: List[Reference] = []
        # The form only edits the path and the line range of a File relation.
        # Other attributes (format, element/function/class, hash) are kept
        # from the existing relation with the same MID.
        existing_file_references: Dict[str, FileReference] = {
            relation_.mid: relation_
            for relation_ in requirement.relations
            if isinstance(relation_, FileReference)
        }
        reference_field: RequirementReferenceFormField
        for reference_field in self.reference_fields:
            ref_uid = reference_field.field_value
            ref_type = reference_field.field_type
            ref_role = reference_field.field_role
            if ref_type == RequirementReferenceFormField.FieldType.PARENT:
                references.append(
                    ParentReqReference(
                        parent=requirement, ref_uid=ref_uid, role=ref_role
                    )
                )
            elif ref_type == RequirementReferenceFormField.FieldType.CHILD:
                references.append(
                    ChildReqReference(
                        parent=requirement, ref_uid=ref_uid, role=ref_role
                    )
                )
            elif ref_type == RequirementReferenceFormField.FieldType.FILE:
                existing_reference = existing_file_references.get(
                    reference_field.field_mid
                )
                existing_entry = (
                    existing_reference.g_file_entry
                    if existing_reference is not None
                    else None
                )
                is_deprecated_entry = existing_entry is not None and (
                    existing_entry.deprecated_function is not None
                    or existing_entry.deprecated_clazz is not None
                )
                file_reference = FileReference(
                    parent=requirement,
                    g_file_entry=FileEntry(
                        parent=None,
                        g_file_format=existing_entry.g_file_format
                        if existing_entry is not None
                        else None,
                        g_file_path=reference_field.field_value,
                        # Keep the legacy "VALUE:" spelling if it was used.
                        g_deprecated_file_path=reference_field.field_value
                        if existing_entry is not None
                        and existing_entry.g_deprecated_file_path is not None
                        else None,
                        g_line_range=reference_field.field_line_range,
                        function=existing_entry.deprecated_function
                        if existing_entry is not None
                        else None,
                        clazz=existing_entry.deprecated_clazz
                        if existing_entry is not None
                        else None,
                        element=existing_entry.element
                        if existing_entry is not None
                        and not is_deprecated_entry
                        else None,
                        id=existing_entry.id
                        if existing_entry is not None
                        and not is_deprecated_entry
                        else None,
                        hash=existing_entry.hash
                        if existing_entry is not None
                        else None,
                    ),
                    role=ref_role,
                )
                file_reference.g_file_entry.parent = file_reference
                file_reference.mid = MID(reference_field.field_mid)
                references.append(file_reference)
            else:
                raise NotImplementedError(ref_type)
        return references

    def enumerate_fields(
        self, multiline: bool
    ) -> Iterator[List[RequirementFormField]]:
        for field_name_, field in self.fields.items():
            try:
                requirement_field: RequirementFormField = field[0]
            except IndexError as index_error_:
                raise AssertionError(
                    f"Expected field name to correspond to an existing field: {field_name_}."
                ) from index_error_

            if multiline:
                if not requirement_field.is_multiline():
                    continue
            else:
                if requirement_field.is_multiline():
                    continue
            yield field

    def enumerate_reference_fields(
        self,
    ) -> Iterator[RequirementReferenceFormField]:
        yield from self.reference_fields

    def enumerate_relation_roles(
        self, relation_field: RequirementReferenceFormField
    ) -> Iterator[Tuple[str, Optional[str], bool]]:
        requirement_element = self.grammar.elements_by_type[self.element_type]
        for relation_ in requirement_element.relations:
            is_current = (
                relation_field.field_type == relation_.relation_type
                and (
                    relation_field.field_role == relation_.relation_role
                    or (
                        relation_field.field_role == ""
                        and relation_.relation_role is None
                    )
                )
            )
            yield relation_.relation_type, relation_.relation_role, is_current

    def validate(
        self,
        *,
        traceability_index: TraceabilityIndex,
        context_document: SDocDocument,
        config: ProjectConfig,
        existing_revision: int,
    ) -> None:
        assert isinstance(traceability_index, TraceabilityIndex)
        assert isinstance(context_document, SDocDocument)

        if self.revision != existing_revision:
            self.add_error(
                "_GENERAL_",
                (
                    "Cannot update the node because it has already been "
                    "modified by another update action."
                ),
            )
            return

        #
        # Ensure that at least one field must be non-empty.
        #
        at_least_one_non_empty_field_present = False
        for field_fields_ in self.fields.values():
            for field_ in field_fields_:
                if len(field_.field_value) > 0:
                    at_least_one_non_empty_field_present = True
                    break
            if at_least_one_non_empty_field_present:
                break
        if not at_least_one_non_empty_field_present:
            self.add_error(
                "_GENERAL_",
                "At least one node field must be non-empty.",
            )

        #
        # MID uniqueness check.
        # FIXME: MID uniqueness if a node is updated.
        # """
        if self.is_new and "MID" in self.fields:
            new_node_mid = self.fields["MID"][0].field_value
            if len(new_node_mid) > 0:
                existing_node_with_this_mid = (
                    traceability_index.get_node_by_mid_weak(MID(new_node_mid))
                )
                if existing_node_with_this_mid is not None:
                    self.add_error(
                        "MID",
                        (
                            f"A node with this MID already exists, "
                            "please select another MID: "
                            f"{new_node_mid}."
                        ),
                    )

        #
        # UID uniqueness check.
        #
        new_node_uid_or_none: Optional[str] = None
        if "UID" in self.fields:
            new_node_uid = self.fields["UID"][0].field_value
            if len(new_node_uid) > 0:
                new_node_uid_or_none = new_node_uid

        if new_node_uid_or_none is not None and (
            self.is_new or self.existing_requirement_uid != new_node_uid_or_none
        ):
            existing_node_with_this_uid = (
                traceability_index.get_node_by_uid_weak(new_node_uid_or_none)
            )
            if existing_node_with_this_uid is not None:
                self.add_error(
                    "UID",
                    (
                        "The chosen UID must be unique. "
                        "Another node with this UID already exists: "
                        f"'{new_node_uid_or_none}'."
                    ),
                )

        #
        # Ensure that UID doesn't have any incoming links if it is going to be
        # renamed or removed.
        #
        if self.existing_requirement_uid is not None:
            if (
                new_node_uid_or_none is None
                or self.existing_requirement_uid != new_node_uid_or_none
            ):
                existing_node: SDocNode = traceability_index.get_node_by_mid(
                    MID(self.requirement_mid)
                )

                existing_incoming_links: Optional[List[InlineLink]] = (
                    traceability_index.get_incoming_links(existing_node)
                )
                if (
                    existing_incoming_links is not None
                    and len(existing_incoming_links) > 0
                ):
                    self.add_error(
                        "UID",
                        (
                            "Renaming a node UID when the node has "
                            "incoming links is not supported yet. "
                            "Please delete all incoming links first."
                        ),
                    )

        requirement_element = self.grammar.elements_by_type[self.element_type]

        for grammar_element_field_ in requirement_element.fields:
            if grammar_element_field_.gef_type == RequirementFieldType.STRING:
                if grammar_element_field_.title not in self.fields:
                    continue

                field_instances = self.fields[grammar_element_field_.title]
                is_multi_instance = len(field_instances) > 1
                for form_field_ in field_instances:
                    field_value = form_field_.field_value
                    # Multi-instance fields (e.g. COMMENT) key errors by field_mid
                    # so each row only shows its own errors.
                    error_key = (
                        form_field_.field_mid
                        if is_multi_instance
                        else grammar_element_field_.title
                    )

                    # If field not empty, validate its markup syntax using the
                    # writer that matches the document's markup (RST by
                    # default, Markdown for Markdown documents).
                    if len(field_value) > 0:
                        markup = (
                            context_document.config.markup
                            if context_document is not None
                            else None
                        )
                        if markup == SDocMarkup.MARKDOWN:
                            (
                                parsed_html,
                                markup_error,
                            ) = MarkdownToHtmlFragmentWriter.write_with_validation(
                                field_value
                            )
                        else:
                            (
                                parsed_html,
                                markup_error,
                            ) = RstToHtmlFragmentWriter(
                                project_config=config,
                                context_document=context_document,
                            ).write_with_validation(field_value)
                        if parsed_html is None:
                            assert markup_error is not None
                            self.add_error(error_key, markup_error)
                    # If field is empty, check if required and validate for emptiness.
                    else:
                        if grammar_element_field_.required:
                            self.add_error(
                                error_key,
                                (
                                    f"Node's {grammar_element_field_.title} must not be empty. "
                                    f"If there is no appropriate value for this field yet, "
                                    f"enter TBD (to be done) or TBC (to be confirmed)."
                                ),
                            )
                        continue

            elif grammar_element_field_.gef_type in (
                RequirementFieldType.SINGLE_CHOICE,
                RequirementFieldType.MULTIPLE_CHOICE,
            ):
                self._validate_choice(grammar_element_field_)

        requirement_uid: Optional[str] = (
            self.fields["UID"][0].field_value if "UID" in self.fields else None
        )
        has_requirement_relations = any(
            reference_field.field_type
            in (
                RequirementReferenceFormField.FieldType.PARENT,
                RequirementReferenceFormField.FieldType.CHILD,
            )
            for reference_field in self.reference_fields
        )
        if has_requirement_relations and (
            requirement_uid is None or len(requirement_uid) == 0
        ):
            self.add_error(
                "UID",
                "Requirement with parent relations must have an UID. "
                "Either provide a parent UID, or "
                "delete the parent requirement relations.",
            )

        if (
            self.existing_requirement_uid is not None
            and self.existing_requirement_uid != requirement_uid
        ):
            if has_requirement_relations:
                self.add_error(
                    "UID",
                    "Not supported yet: "
                    "Renaming a requirement UID when the requirement has "
                    "parent requirement relations. For now, manually delete the "
                    "relations, rename the UID, recreate the relations.",
                )
                self.uid_rename_blocked_by_relations = True

            existing_node = assert_cast(
                traceability_index.get_node_by_uid_weak(
                    self.existing_requirement_uid
                ),
                SDocNode,
            )

            if traceability_index.has_children_requirements(existing_node):
                self.add_error(
                    "UID",
                    "Not supported yet: "
                    "Renaming a requirement UID when the requirement has "
                    "child requirement relations. For now, manually delete the "
                    "relations, rename the UID, recreate the relations.",
                )
                self.uid_rename_blocked_by_relations = True
                return

        if requirement_uid is None:
            for reference_field in self.reference_fields:
                if reference_field.field_type == "File":
                    reference_field.validation_messages.append(
                        "A node must have a UID to have File relations."
                    )

        if requirement_uid is not None:
            relation_target_uids_so_far: Set[str] = set()
            for reference_field in self.reference_fields:
                if reference_field.field_type == "File":
                    self._validate_file_relation(
                        reference_field, traceability_index, config
                    )
                    continue
                if reference_field.field_type in ("Parent", "Child"):
                    link_uid = reference_field.field_value
                    if len(link_uid) == 0:
                        reference_field.validation_messages.append(
                            "Requirement relation UID must not be empty."
                        )
                        continue
                    elif not traceability_index.has_node_connections(link_uid):
                        reference_field.validation_messages.append(
                            f'Parent requirement with an UID "{link_uid}" '
                            f"does not exist."
                        )
                        continue

                    # Validate that every UID can be only referenced once.
                    if link_uid in relation_target_uids_so_far:
                        reference_field.validation_messages.append(
                            f'A target requirement with a UID "{link_uid}" '
                            "is referenced more than once. Multiple relations "
                            "to the same target requirement are not allowed."
                        )
                        continue
                    relation_target_uids_so_far.add(link_uid)

                    # Check if the target document supports a given relation.
                    node_grammar_element: GrammarElement = (
                        self.grammar.elements_by_type[self.element_type]
                    )
                    field_role_or_none = (
                        reference_field.field_role
                        if reference_field.field_role is not None
                        and len(reference_field.field_role) > 0
                        else None
                    )

                    # This is not a realistic case to happen when a node is
                    # edited in UI because the UI dropdown element whitelists
                    # the available relation types.
                    # Using an assert anyway just to make sure.
                    assert node_grammar_element.has_relation_type_role(
                        reference_field.field_type, field_role_or_none
                    )

                    self._validate_no_cycle_by_new_node(
                        traceability_index, reference_field, requirement_uid
                    )

    @staticmethod
    def _validate_file_relation(
        reference_field: RequirementReferenceFormField,
        traceability_index: TraceabilityIndex,
        config: ProjectConfig,
    ) -> None:
        """
        Validate the path and the optional line range of a File relation.
        """
        if not config.is_activated_requirements_to_source_traceability():
            reference_field.validation_messages.append(
                "File relations require the "
                "REQUIREMENT_TO_SOURCE_TRACEABILITY feature to be enabled "
                "in the project config."
            )
            return

        file_path = reference_field.field_value
        if len(file_path) == 0:
            reference_field.validation_messages.append(
                "File path must not be empty."
            )
        elif (
            traceability_index.get_file_traceability_index().get_coverage_info_weak(
                file_path
            )
            is None
        ):
            reference_field.validation_messages.append(
                f'File "{file_path}" does not exist among the source files '
                "found by StrictDoc."
            )

        line_range = reference_field.field_line_range
        if len(line_range) > 0:
            match = re.fullmatch(r"\s*(\d+)\s*,\s*(\d+)\s*", line_range)
            if match is None:
                reference_field.validation_messages.append(
                    'Line range must have the format "start, end", '
                    'for example "1, 10".'
                )
                return
            start, end = int(match.group(1)), int(match.group(2))
            if start < 1 or start > end:
                reference_field.validation_messages.append(
                    "Line range start must be at least 1 and not greater "
                    "than its end."
                )
                return
            # Normalize to the canonical SDoc LINE_RANGE format.
            reference_field.field_line_range = f"{start}, {end}"

    @staticmethod
    def _validate_no_cycle_by_new_node(
        traceability_index: TraceabilityIndex,
        reference_field: RequirementReferenceFormField,
        requirement_uid: str,
    ) -> None:
        """
        Check if a relation being added by a new node would form a cycle.
        """

        ref_uid = reference_field.field_value

        def parent_lambda(node_id: str) -> List[str]:
            node = traceability_index.graph_database.get_link_value(
                link_type=GraphLinkType.UID_TO_NODE,
                lhs_node=node_id,
            )
            return list(
                map(
                    lambda node_: node_.reserved_uid,
                    traceability_index.graph_database.get_link_values(
                        link_type=GraphLinkType.NODE_TO_PARENT_NODES,
                        lhs_node=node,
                        edge=ALL_EDGES,
                    ),
                )
            )

        def child_lambda(node_id: str) -> List[str]:
            node = traceability_index.graph_database.get_link_value(
                link_type=GraphLinkType.UID_TO_NODE,
                lhs_node=node_id,
            )
            return list(
                map(
                    lambda node_: node_.reserved_uid,
                    traceability_index.graph_database.get_link_values(
                        link_type=GraphLinkType.NODE_TO_CHILD_NODES,
                        lhs_node=node,
                        edge=ALL_EDGES,
                    ),
                )
            )

        relations_lambda = (
            parent_lambda
            if reference_field.field_type == "Parent"
            else child_lambda
        )

        cycle_detector = SingleShotTreeCycleDetector()
        try:
            cycle_detector.check_node(
                requirement_uid,
                ref_uid,
                relations_lambda,
            )
        except DocumentTreeError as error_:
            reference_field.validation_messages.append(
                error_.to_validation_message()
            )

    def _validate_choice(
        self, grammar_element_field: GrammarElementField
    ) -> None:
        field_0 = self.fields[grammar_element_field.title][0]
        if len(field_0.field_value) == 0:
            if grammar_element_field.required:
                self.add_error(
                    grammar_element_field.title,
                    (
                        f"Node's {grammar_element_field.title} must not be empty. "
                        f"If there is no appropriate value for this field yet, "
                        f"enter TBD (to be done)."
                    ),
                )
            # Empty non-required fields are valid.
            return

        choice_grammar_element_field: Union[
            GrammarElementFieldSingleChoice,
            GrammarElementFieldMultipleChoice,
        ] = assert_cast(
            grammar_element_field,
            (
                GrammarElementFieldSingleChoice,
                GrammarElementFieldMultipleChoice,
            ),
        )
        if (
            grammar_element_field.gef_type == RequirementFieldType.SINGLE_CHOICE
            and field_0.field_value not in choice_grammar_element_field.options
            and field_0.field_value not in ("TBD", "TBC")
        ):
            self.add_error(
                grammar_element_field.title,
                (
                    f"Node's {grammar_element_field.title} must be a value one of "
                    f"{', '.join(choice_grammar_element_field.options)}."
                ),
            )
        elif (
            grammar_element_field.gef_type
            == RequirementFieldType.MULTIPLE_CHOICE
        ):
            choices = [
                choice.strip() for choice in field_0.field_value.split(",")
            ]
            if all(
                choice in choice_grammar_element_field.options
                or choice in ("TBD", "TBC")
                for choice in choices
            ):
                field_0.field_value = ", ".join(choices)
            else:
                self.add_error(
                    grammar_element_field.title,
                    (
                        f"Node's {grammar_element_field.title} must not contain"
                        f" values other than {', '.join(choice_grammar_element_field.options)}."
                    ),
                )
