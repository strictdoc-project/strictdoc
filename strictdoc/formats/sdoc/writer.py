import os.path
from pathlib import Path
from typing import TYPE_CHECKING, Dict, List, Optional, Tuple

from strictdoc.core.document_iterator import SDocDocumentIterator
from strictdoc.core.document_meta import DocumentMeta
from strictdoc.core.project_config import ProjectConfig
from strictdoc.formats.markdown.formatter import wrap_md_text
from strictdoc.formats.markdown.md_pipe_table_aligner import format_pipe_tables
from strictdoc.formats.rst.formatter import wrap_rst_text
from strictdoc.formats.rst.rst_grid_table_aligner import format_grid_tables
from strictdoc.formats.sdoc.constants import SDocMarkup
from strictdoc.formats.sdoc.models.document import SDocDocument
from strictdoc.formats.sdoc.models.document_from_file import DocumentFromFile
from strictdoc.formats.sdoc.models.document_view import (
    DefaultViewElement,
    ViewElement,
)
from strictdoc.formats.sdoc.models.grammar_element import (
    GrammarElementFieldMultipleChoice,
    GrammarElementFieldSingleChoice,
    GrammarElementFieldString,
    GrammarElementFieldTag,
    GrammarElementFieldType,
    GrammarElementRelationType,
    RequirementFieldType,
)
from strictdoc.formats.sdoc.models.model import (
    SDocElementIF,
)
from strictdoc.formats.sdoc.models.node import (
    SDocCompositeNode,
    SDocNode,
)
from strictdoc.formats.sdoc.models.reference import (
    ChildReqReference,
    FileReference,
    ParentReqReference,
    Reference,
)
from strictdoc.formats.sdoc.node_filter import NodeFilter
from strictdoc.helpers.cast import assert_cast
from strictdoc.helpers.string import ensure_newline

if TYPE_CHECKING:
    from strictdoc.formats.sdoc.models.document_config import DocumentConfig
    from strictdoc.formats.sdoc.models.document_grammar import DocumentGrammar


class SDWriter:
    def __init__(
        self,
        project_config: ProjectConfig,
        node_filter: Optional[NodeFilter] = None,
        format_tables: bool = False,
    ) -> None:
        self.project_config: ProjectConfig = project_config
        self.node_filter: Optional[NodeFilter] = node_filter
        # Align the misaligned RST and Markdown tables of the multiline
        # fields, as the Format table button of the Web UI does.
        self.format_tables: bool = format_tables

    def write_to_file(self, document: SDocDocument) -> None:
        document_content, fragments_dict = self.write_with_fragments(document)

        document_meta: DocumentMeta = assert_cast(document.meta, DocumentMeta)

        with Path(document_meta.input_doc_full_path).open(
            "w", encoding="utf8"
        ) as output_file:
            output_file.write(document_content)

        path_to_output_file_dir = os.path.dirname(
            document_meta.input_doc_full_path
        )
        Path(path_to_output_file_dir).mkdir(parents=True, exist_ok=True)

        for fragment_path_, fragment_content_ in fragments_dict.items():
            path_to_output_fragment = os.path.join(
                path_to_output_file_dir, fragment_path_
            )
            with Path(path_to_output_fragment).open(
                "w", encoding="utf8"
            ) as file_:
                file_.write(fragment_content_)

    def write(self, document: SDocDocument) -> str:
        document_output, _ = self.write_with_fragments(document)
        return document_output

    def write_with_fragments(
        self, document: SDocDocument
    ) -> Tuple[str, Dict[str, str]]:
        fragments_dict: Dict[str, str] = {}

        document_iterator = SDocDocumentIterator(document)
        output = ""

        output += "[DOCUMENT]"
        output += "\n"

        if document.mid_permanent or document.config.enable_mid:
            output += "MID: "
            output += document.reserved_mid
            output += "\n"

        output += "TITLE: "
        output += document.title
        output += "\n"

        document_config: DocumentConfig = document.config
        if document_config:
            uid = document_config.uid
            if uid:
                output += f"UID: {uid}"
                output += "\n"

            version = document_config.version
            if version:
                output += f"VERSION: {version}"
                output += "\n"

            date = document_config.date
            if date is not None:
                output += f"DATE: {date}"
                output += "\n"

            classification = document_config.classification
            if classification is not None:
                output += f"CLASSIFICATION: {classification}"
                output += "\n"

            requirement_prefix = document_config.requirement_prefix
            if requirement_prefix is not None:
                output += f"PREFIX: {requirement_prefix}"
                output += "\n"

            root = document_config.root
            if root is not None:
                output += "ROOT: "
                output += "True" if root else "False"
                output += "\n"

            enable_mid = document_config.enable_mid
            relation_field = document_config.relation_field
            markup = document_config.markup
            auto_levels_specified = document_config.ng_auto_levels_specified
            layout = document_config.layout
            requirement_style = document_config.requirement_style
            requirement_in_toc = document_config.requirement_in_toc
            default_view = document_config.default_view

            if (
                enable_mid is not None
                or relation_field is not None
                or markup is not None
                or auto_levels_specified
                or layout is not None
                or requirement_style is not None
                or requirement_in_toc is not None
                or default_view is not None
            ):
                output += "OPTIONS:"
                output += "\n"

                if enable_mid is not None:
                    output += "  ENABLE_MID: "
                    output += "True" if enable_mid else "False"
                    output += "\n"

                if relation_field is not None:
                    output += "  RELATION_FIELD: "
                    output += relation_field
                    output += "\n"

                if markup is not None:
                    output += "  MARKUP: "
                    output += markup
                    output += "\n"

                if auto_levels_specified:
                    output += "  AUTO_LEVELS: "
                    output += "On" if document_config.auto_levels else "Off"
                    output += "\n"

                if layout is not None:
                    output += "  LAYOUT: "
                    output += layout
                    output += "\n"

                if requirement_style is not None:
                    output += "  VIEW_STYLE: "
                    output += requirement_style
                    output += "\n"

                if requirement_in_toc is not None:
                    output += "  NODE_IN_TOC: "
                    output += requirement_in_toc
                    output += "\n"

                if default_view is not None:
                    output += "  DEFAULT_VIEW: "
                    output += default_view
                    output += "\n"

            custom_metadata = document_config.custom_metadata
            if custom_metadata is not None:
                output += "METADATA:"
                output += "\n"

                for keyvalue_pair in custom_metadata.entries:
                    if keyvalue_pair.key is not None:
                        output += (
                            "  "
                            + keyvalue_pair.key
                            + ": "
                            + keyvalue_pair.get_text_value()
                        )
                        output += "\n"

        document_view = document.view
        assert len(document_view.views) > 0
        if not isinstance(document_view.views[0], DefaultViewElement):
            views = document_view.views
            output += "VIEWS:"
            output += "\n"
            for view in views:
                output += f"- ID: {view.view_id}\n"
                if view.name is not None:
                    output += f"  NAME: {view.name}\n"
                assert len(view.tags) > 0
                output += "  TAGS:\n"
                for tag in view.tags:
                    output += f"  - OBJECT_TYPE: {tag.object_type}\n"
                    output += "    VISIBLE_FIELDS:\n"
                    for field in tag.visible_fields:
                        output += f"    - NAME: {field.name}\n"
                        placement = field.placement
                        if placement:
                            output += f"      PLACEMENT: {placement}\n"
                hidden_tags = view.hidden_tags
                if hidden_tags is not None and len(hidden_tags) > 0:
                    output += "  HIDDEN_TAGS:\n"
                    for hidden_tag in hidden_tags:
                        output += f"  - {hidden_tag.hidden_tag}\n"

        assert document.grammar is not None
        document_grammar: DocumentGrammar = document.grammar
        if not document_grammar.is_default:
            output += "\n[GRAMMAR]\n"
            if document_grammar.import_from_file is not None:
                output += (
                    f"IMPORT_FROM_FILE: {document_grammar.import_from_file}\n"
                )
            else:
                output += "ELEMENTS:\n"
                for element in document_grammar.elements:
                    output += "- TAG: "
                    output += element.tag
                    output += "\n"

                    if (
                        element.property_is_composite is not None
                        or element.property_prefix is not None
                        or element.property_view_style is not None
                    ):
                        output += "  PROPERTIES:\n"
                        if element.property_is_composite is not None:
                            output += "    IS_COMPOSITE: "
                            output += (
                                "True"
                                if element.property_is_composite
                                else "False"
                            )
                            output += "\n"
                        if element.property_prefix is not None:
                            output += "    PREFIX: "
                            output += element.property_prefix
                            output += "\n"
                        if element.property_view_style is not None:
                            output += "    VIEW_STYLE: "
                            output += element.property_view_style
                            output += "\n"

                    output += "  FIELDS:\n"
                    for grammar_field in element.fields:
                        output += SDWriter._print_grammar_field_type(
                            grammar_field
                        )

                    relations: List[GrammarElementRelationType] = (
                        element.relations
                    )

                    if len(relations) > 0:
                        output += "  RELATIONS:\n"

                        for element_relation in relations:
                            output += (
                                f"  - TYPE: {element_relation.relation_type}\n"
                            )
                            if element_relation.relation_role is not None:
                                output += f"    ROLE: {element_relation.relation_role}\n"
                            if (
                                element_relation.reverse_relation_role
                                is not None
                            ):
                                output += f"    REVERSE_ROLE: {element_relation.reverse_relation_role}\n"

        output += "\n"

        output += self._print_node(
            document,
            document,
            document_iterator,
        )
        output = output.rstrip()
        output += "\n"

        return output, fragments_dict

    def _print_node(
        self,
        root_node: SDocElementIF,
        document: SDocDocument,
        document_iterator: SDocDocumentIterator,
    ) -> str:
        # Currently, auto-generated nodes are never written back to file system.
        # We could revisit this in the future.
        if root_node.autogen:
            return ""

        assert isinstance(document_iterator, SDocDocumentIterator), (
            document_iterator
        )

        if isinstance(root_node, SDocDocument):
            output = ""

            for node_ in root_node.section_contents:
                if (
                    self.node_filter is not None
                    and not self.node_filter.is_whitelisted(node_)
                ):
                    continue
                output += self._print_node(
                    node_,
                    document,
                    document_iterator=document_iterator,
                )
            return output

        if isinstance(root_node, DocumentFromFile):
            document_from_file: DocumentFromFile = assert_cast(
                root_node, DocumentFromFile
            )
            return self._print_document_from_file(document_from_file)

        if isinstance(root_node, SDocNode):
            output = ""

            if (
                isinstance(root_node, SDocCompositeNode)
                or root_node.is_composite
            ):
                output += "[["
                output += root_node.node_type
                output += "]]\n"
            else:
                output += "["
                output += root_node.node_type
                output += "]\n"

            output += self._print_requirement_fields(
                section_content=root_node, document=document
            )
            output += "\n"

            if (
                isinstance(root_node, SDocCompositeNode)
                or root_node.is_composite
            ):
                if root_node.section_contents is not None:
                    for node_ in root_node.section_contents:
                        if (
                            self.node_filter is not None
                            and not self.node_filter.is_whitelisted(node_)
                        ):
                            continue
                        output += self._print_node(
                            node_, document, document_iterator=document_iterator
                        )

                if (
                    isinstance(root_node, SDocCompositeNode)
                    or root_node.is_composite
                ):
                    output += "[[/"
                    output += root_node.node_type
                    output += "]]\n"
                    output += "\n"

            return output

        msg = "Must not reach here"  # pragma: no cover
        raise AssertionError(msg)  # pragma: no cover

    @staticmethod
    def _print_document_from_file(document_from_file: DocumentFromFile) -> str:
        assert isinstance(document_from_file, DocumentFromFile)
        output = ""
        output += "[DOCUMENT_FROM_FILE]"
        output += "\n"

        output += "FILE: "
        output += document_from_file.file
        output += "\n\n"

        return output

    def _print_requirement_fields(
        self, section_content: SDocNode, document: SDocDocument
    ) -> str:
        assert document.grammar is not None

        output = ""

        # Only an explicitly requested view (export --view) filters the fields.
        # Otherwise, e.g., when the server saves a document, all fields are
        # written because a view only affects what is displayed.
        current_view: Optional[ViewElement] = (
            document.view.get_current_view(self.project_config.view)
            if self.project_config.view is not None
            else None
        )
        element = document.grammar.elements_by_type[section_content.node_type]

        for element_field in element.fields:
            field_name = element_field.title
            if field_name not in section_content.ordered_fields_lookup:
                if field_name == "MID" and document.config.enable_mid:
                    output += "MID: "
                    output += section_content.reserved_mid
                    output += "\n"
                continue
            if current_view is not None and not current_view.includes_field(
                section_content.node_type, field_name
            ):
                continue
            fields = section_content.ordered_fields_lookup[field_name]

            for field in fields:
                if not field.is_document_origin():
                    continue

                field_value = field.get_text_value()
                assert len(field_value) > 0

                if field.is_multiline():
                    output += f"{field_name}: >>>"
                    output += "\n"
                    if field_value != "\n":
                        effective_value = field_value
                        markup = document.config.get_markup()
                        if self.format_tables:
                            if markup == SDocMarkup.MARKDOWN:
                                effective_value = format_pipe_tables(
                                    effective_value
                                )
                            elif markup == SDocMarkup.RST:
                                effective_value = format_grid_tables(
                                    effective_value
                                )
                        if self.project_config.document_line_width is not None:
                            line_width = self.project_config.document_line_width
                            if markup == SDocMarkup.MARKDOWN:
                                effective_value = wrap_md_text(
                                    effective_value, line_width
                                )
                            else:
                                effective_value = wrap_rst_text(
                                    effective_value, line_width
                                )
                        output += ensure_newline(effective_value)
                    output += "<<<"
                    output += "\n"
                else:
                    output += f"{field_name}: "
                    output += field_value
                    output += "\n"

        output += SDWriter._print_requirement_relations(section_content)

        return output

    @staticmethod
    def _print_grammar_field_type(
        grammar_field: GrammarElementFieldType,
    ) -> str:
        output = ""
        output += "  - TITLE: "
        output += grammar_field.title
        output += "\n"
        if grammar_field.human_title is not None:
            output += "    HUMAN_TITLE: "
            output += grammar_field.human_title
            output += "\n"
        output += "    TYPE: "

        if isinstance(grammar_field, GrammarElementFieldString):
            output += RequirementFieldType.STRING
        elif isinstance(grammar_field, GrammarElementFieldSingleChoice):
            output += RequirementFieldType.SINGLE_CHOICE
            output += "("
            output += ", ".join(grammar_field.get_unprocessed_options())
            output += ")"
        elif isinstance(grammar_field, GrammarElementFieldMultipleChoice):
            output += RequirementFieldType.MULTIPLE_CHOICE
            output += "("
            output += ", ".join(grammar_field.options)
            output += ")"
        elif isinstance(grammar_field, GrammarElementFieldTag):
            output += RequirementFieldType.TAG
        else:
            raise NotImplementedError from None  # pragma: no cover

        output += "\n"
        output += "    REQUIRED: "
        output += "True" if grammar_field.required else "False"
        output += "\n"
        return output

    @classmethod
    def _print_requirement_relations(cls, requirement: SDocNode) -> str:
        assert isinstance(requirement, SDocNode)

        if len(requirement.relations) == 0:
            return ""

        output = "RELATIONS:\n"

        reference: Reference
        for reference in requirement.relations:
            output += "- TYPE: "
            output += reference.ref_type
            output += "\n"

            if isinstance(reference, FileReference):
                ref: FileReference = reference
                if ref.role is not None:
                    output += "  ROLE: "
                    output += ref.role
                    output += "\n"
                file_format = ref.get_file_format()
                if file_format:
                    output += "  FORMAT: "
                    output += file_format
                    output += "\n"

                if ref.g_file_entry.g_deprecated_file_path is not None:
                    output += "  VALUE: "
                else:
                    output += "  PATH: "

                output += ref.get_posix_path()
                output += "\n"
                if (
                    ref.g_file_entry.deprecated_function is None
                    and ref.g_file_entry.deprecated_clazz is None
                    and ref.g_file_entry.element is not None
                    and ref.g_file_entry.id is not None
                ):
                    output += "  ELEMENT: "
                    output += ref.g_file_entry.element
                    output += "\n"
                    output += "  ID: "
                    output += ref.g_file_entry.id
                    output += "\n"
                elif (
                    ref.g_file_entry.deprecated_function is None
                    and ref.g_file_entry.deprecated_clazz is None
                    and ref.g_file_entry.id is not None
                    and ref.g_file_entry.line_range is None
                ):
                    output += "  ID: "
                    output += ref.g_file_entry.id
                    output += "\n"
                elif ref.g_file_entry.line_range is not None:
                    output += "  LINE_RANGE: "
                    output += str(ref.g_file_entry.line_range[0])
                    output += ", "
                    output += str(ref.g_file_entry.line_range[1])
                    output += "\n"
                elif ref.g_file_entry.deprecated_function is not None:
                    output += "  FUNCTION: "
                    output += str(ref.g_file_entry.deprecated_function)
                    output += "\n"
                elif ref.g_file_entry.deprecated_clazz is not None:
                    output += "  CLASS: "
                    output += str(ref.g_file_entry.deprecated_clazz)
                    output += "\n"

                if ref.g_file_entry.hash is not None:
                    output += "  HASH: "
                    output += str(ref.g_file_entry.hash)
                    output += "\n"

            elif isinstance(reference, ParentReqReference):
                parent_reference: ParentReqReference = reference
                output += "  VALUE: "
                output += parent_reference.ref_uid
                output += "\n"
                if parent_reference.role is not None:
                    output += "  ROLE: "
                    output += parent_reference.role
                    output += "\n"
            elif isinstance(reference, ChildReqReference):
                child_reference: ChildReqReference = reference
                output += "  VALUE: "
                output += child_reference.ref_uid
                output += "\n"
                if child_reference.role is not None:
                    output += "  ROLE: "
                    output += child_reference.role
                    output += "\n"
            else:
                msg = "Must not reach here."  # pragma: no cover
                raise AssertionError(msg)  # pragma: no cover
        return output
