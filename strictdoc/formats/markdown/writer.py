import re
from pathlib import Path
from typing import ClassVar, Dict, List, Optional, Sequence, Tuple

from strictdoc.core.document_meta import DocumentMeta
from strictdoc.formats.markdown.formatter import wrap_md_text
from strictdoc.formats.markdown.front_matter import serialize_front_matter
from strictdoc.formats.markdown.md_pipe_table_aligner import format_pipe_tables
from strictdoc.formats.markdown.metadata_layout import (
    RESERVED_METADATA_KEYS,
    place_metadata_entries,
)
from strictdoc.formats.markdown.reader import SDMarkdownReader
from strictdoc.formats.sdoc.models.document import SDocDocument
from strictdoc.formats.sdoc.models.document_config import (
    DocumentCustomMetadataKeyValuePair,
)
from strictdoc.formats.sdoc.models.document_grammar import DocumentGrammar
from strictdoc.formats.sdoc.models.grammar_element import (
    GrammarElementFieldMultipleChoice,
    GrammarElementFieldSingleChoice,
    GrammarElementFieldType,
    GrammarElementRelationType,
    RequirementFieldType,
)
from strictdoc.formats.sdoc.models.node import SDocNode
from strictdoc.formats.sdoc.models.reference import (
    ChildReqReference,
    FileReference,
    ParentReqReference,
)
from strictdoc.helpers.cast import assert_cast


class SDMarkdownWriter:
    # Reverse of SDMarkdownReader.default_grammar_field_aliases: the Markdown
    # surface convention for the built-in default grammar applies regardless
    # of which concrete grammar object produced the document (a genuinely
    # markdown-authored document, or one converted from SDoc/ReqIF/Excel),
    # so this is independent of any particular grammar's human_title.
    _default_grammar_field_surface_names: ClassVar[Dict[str, str]] = {
        internal: surface
        for surface, internal in (
            SDMarkdownReader.default_grammar_field_aliases.items()
        )
    }

    @staticmethod
    def write(
        document: SDocDocument,
        line_width: Optional[int] = None,
        format_tables: bool = False,
    ) -> str:
        top_level_blocks: List[str] = []
        front_matter_entries, h1_metadata_block_entries = (
            place_metadata_entries(
                document.ng_markdown_metadata_layout,
                SDMarkdownWriter._collect_reserved_document_metadata(document),
                SDMarkdownWriter._collect_custom_document_metadata(document),
            )
        )
        if len(h1_metadata_block_entries) > 0:
            top_level_blocks.append(
                SDMarkdownWriter._serialize_meta_fields(
                    h1_metadata_block_entries
                )
            )

        for node in document.section_contents:
            if not isinstance(node, SDocNode):
                continue
            node_block = SDMarkdownWriter._serialize_node(
                node=node,
                heading_level=2,
                line_width=line_width,
                format_tables=format_tables,
                parent_supports_flat_children=False,
            )
            if node_block is None or len(node_block) == 0:
                continue
            top_level_blocks.append(node_block)

        output = ""
        if len(front_matter_entries) > 0:
            output += serialize_front_matter(front_matter_entries) + "\n\n"
        output += "# " + SDMarkdownWriter._to_lf(document.title)
        if len(top_level_blocks) > 0:
            output += "\n\n"
            output += "\n\n".join(top_level_blocks)
        output += "\n"
        return SDMarkdownWriter._to_lf(output)

    @staticmethod
    def write_to_file(
        document: SDocDocument,
        line_width: Optional[int] = None,
        format_tables: bool = False,
    ) -> None:
        document_content = SDMarkdownWriter.write(
            document, line_width=line_width, format_tables=format_tables
        )
        document_meta: DocumentMeta = assert_cast(document.meta, DocumentMeta)
        with Path(document_meta.input_doc_full_path).open(
            "w", encoding="utf8"
        ) as output_file:
            output_file.write(document_content)

    @staticmethod
    def _collect_reserved_document_metadata(
        document: SDocDocument,
    ) -> List[Tuple[str, str]]:
        """
        Collect the reserved metadata fields from the document options.

        The document options are the source of truth for the reserved
        fields. The web interface edits the document options, not the
        reserved entries of the custom metadata.
        """
        reserved_values = {
            "Grammar": (
                document.grammar.import_from_file
                if document.grammar is not None
                else None
            ),
            "UID": document.config.uid,
            "Version": document.config.version,
            "Date": document.config.date,
            "Classification": document.config.classification,
            "Prefix": document.config.requirement_prefix,
        }
        reserved_entries: List[Tuple[str, str]] = []
        for key_ in RESERVED_METADATA_KEYS:
            value_ = reserved_values[key_]
            if value_ is not None:
                reserved_entries.append((key_, value_))
        return reserved_entries

    @staticmethod
    def _collect_custom_document_metadata(
        document: SDocDocument,
    ) -> List[Tuple[str, str]]:
        custom_entries: List[Tuple[str, str]] = []
        custom_metadata = document.config.custom_metadata
        if custom_metadata is None:
            return custom_entries
        for entry_ in custom_metadata.entries:
            if (
                not isinstance(entry_, DocumentCustomMetadataKeyValuePair)
                or entry_.key is None
                or entry_.key in RESERVED_METADATA_KEYS
            ):
                continue
            custom_entries.append((entry_.key, entry_.get_text_value()))
        return custom_entries

    @staticmethod
    def _serialize_node(
        node: SDocNode,
        heading_level: int,
        line_width: Optional[int] = None,
        format_tables: bool = False,
        parent_supports_flat_children: bool = False,
    ) -> Optional[str]:
        if node.autogen:
            return None

        if node.node_type == "TEXT":
            return SDMarkdownWriter._serialize_text_node(
                node, line_width=line_width, format_tables=format_tables
            )

        # A titleless node (SDOC-MD-29) has no heading of its own, so it can
        # only round-trip as a flat sibling record (SDOC-MD-35) written
        # directly into the parent's body. That convention is only readable
        # back when the parent is a SECTION (its own **Type**: SECTION marker
        # is what tells the reader to look for flat-record boundaries inside
        # its body); a titleless node directly under the document root, or
        # under a REQUIREMENT, has no such container and would either merge
        # into unrelated sibling content or be misread on the next parse, so
        # it is dropped instead, same as before this node type was supported.
        if node.reserved_title is None and not parent_supports_flat_children:
            return None

        body_blocks: List[str] = []
        own_fields_block = SDMarkdownWriter._serialize_node_fields(
            node, line_width=line_width, format_tables=format_tables
        )
        if own_fields_block is not None and len(own_fields_block) > 0:
            body_blocks.append(own_fields_block)

        node_supports_flat_children = node.node_type == "SECTION"
        for child_node in node.section_contents:
            if isinstance(child_node, SDocNode):
                child_block = SDMarkdownWriter._serialize_node(
                    node=child_node,
                    heading_level=heading_level + 1,
                    line_width=line_width,
                    format_tables=format_tables,
                    parent_supports_flat_children=node_supports_flat_children,
                )
                if child_block is None or len(child_block) == 0:
                    continue
                body_blocks.append(child_block)

        if node.reserved_title is None:
            if len(body_blocks) == 0:
                return None
            return "\n\n".join(body_blocks)

        heading_hashes = "#" * max(1, heading_level)
        heading_text = (
            f"{heading_hashes} {SDMarkdownWriter._to_lf(node.reserved_title)}"
        )

        if len(body_blocks) == 0:
            return heading_text

        return heading_text + "\n\n" + "\n\n".join(body_blocks)

    @staticmethod
    def _serialize_node_fields(
        node: SDocNode,
        line_width: Optional[int] = None,
        format_tables: bool = False,
    ) -> Optional[str]:
        meta_fields: List[Tuple[str, str]] = []
        content_fields: List[Tuple[str, str]] = []

        document = node.get_document()
        document_grammar = None
        element = None
        if document is not None and document.grammar is not None:
            document_grammar = assert_cast(document.grammar, DocumentGrammar)
            element = document_grammar.elements_by_type.get(
                node.node_type, None
            )

        # Determine whether MID will be auto-injected for this node (MD-24).
        # The default grammar also carries MID, so guard with is_default to
        # avoid injecting MID into plain Markdown documents.
        should_inject_mid = (
            document_grammar is not None
            and not document_grammar.is_default
            and element is not None
            and "MID" in element.fields_map
            and "MID" not in node.ordered_fields_lookup
        )

        # Emit Type for every non-TEXT node when:
        # - the grammar defines element types beyond the built-in set (MD-26), OR
        # - a SECTION node carries a MID field (MD-24) or a UID field: the
        #   reader classifies a heading with a MID or a UID and a statement as
        #   a REQUIREMENT. Type: SECTION must accompany the MID or the UID on
        #   every write so the node stays a SECTION on re-read.
        section_has_mid_or_uid = node.node_type == "SECTION" and (
            should_inject_mid
            or "MID" in node.ordered_fields_lookup
            or "UID" in node.ordered_fields_lookup
        )
        # A SECTION whose children are titleless flat records (SDOC-MD-35)
        # must keep its own explicit **Type**: SECTION marker: without it,
        # a re-read cannot tell the heading apart from a heading that simply
        # holds prose, and raises the "flat records require Type: SECTION"
        # validation error introduced for that ambiguity.
        section_has_flat_children = node.node_type == "SECTION" and any(
            isinstance(child, SDocNode)
            and child.node_type != "TEXT"
            and child.reserved_title is None
            for child in node.section_contents
        )
        # A titleless node (SDOC-MD-29) has no heading to distinguish it from
        # surrounding content, so its own **Type**: marker is what lets a
        # re-read find the record boundary (SDOC-MD-35): emit it
        # unconditionally, regardless of grammar.
        if node.node_type != "TEXT" and (
            node.reserved_title is None
            or section_has_flat_children
            or (
                document_grammar is not None
                and (
                    document_grammar.has_custom_elements()
                    or section_has_mid_or_uid
                )
            )
        ):
            meta_fields.append(("Type", node.node_type))

        if should_inject_mid:
            meta_fields.append(("MID", node.reserved_mid))

        for field in node.enumerate_fields():
            if field.field_name == "TITLE":
                continue

            field_name = field.field_name
            field_value = SDMarkdownWriter._to_lf(field.get_text_value())

            if element is None or field_name not in element.fields_map:
                is_content_field = field.is_multiline() or (
                    SDMarkdownWriter._is_multi_paragraph(field_value)
                )
            else:
                is_content_field = element.is_field_multiline(field_name)

            # The 8 reserved field roles (Title/Statement/Rationale/Comment/
            # Level/Status/Tags/Prefix) always use this fixed Markdown
            # surface convention on write-back, for the default grammar AND
            # any custom grammar, since their internal key is always ALL_CAPS
            # (see default_grammar_field_aliases). Any other field keeps its
            # raw key: a custom grammar's **Human title** on such a field is
            # an arbitrary display string (e.g. "Example Human Title" for
            # "DERIVED_RATIONALE") that would not round-trip if written back
            # as the field's key.
            surface_field_name = (
                SDMarkdownWriter._default_grammar_field_surface_names.get(
                    field_name, field_name
                )
            )

            if is_content_field:
                content_fields.append((surface_field_name, field_value))
            else:
                meta_fields.append((surface_field_name, field_value))

        relations_block = SDMarkdownWriter._serialize_relations(node)

        field_blocks: List[str] = []
        if len(meta_fields) > 0:
            field_blocks.append(
                SDMarkdownWriter._serialize_meta_fields(meta_fields)
            )
        if relations_block is not None:
            relations_field_block = f"**Relations**:\n{relations_block}"
            if len(meta_fields) > 0:
                field_blocks[-1] = (
                    f"{field_blocks[-1]}\n{relations_field_block}"
                )
            else:
                field_blocks.append(relations_field_block)
        if len(content_fields) > 0:
            field_blocks.append(
                SDMarkdownWriter._serialize_content_fields(
                    content_fields,
                    line_width=line_width,
                    format_tables=format_tables,
                )
            )

        if len(field_blocks) == 0:
            return None
        return "\n\n".join(field_blocks)

    @staticmethod
    def _serialize_relations(node: SDocNode) -> Optional[str]:
        """
        Serialize all relations to a multiline dict-list block.

        Returns the block *value* (the bullet list), or None when there are no
        relations. The caller emits the **Relations** header directly after the
        metadata block, without an empty line.
        """
        if len(node.relations) == 0:
            return None

        item_lines: List[str] = []
        for relation in node.relations:
            if isinstance(relation, ParentReqReference):
                item = SDMarkdownWriter._serialize_relation_dict(
                    kv=[
                        ("Type", "Parent"),
                        ("ID", relation.ref_uid),
                        ("Role", relation.role),
                    ]
                )
            elif isinstance(relation, ChildReqReference):
                item = SDMarkdownWriter._serialize_relation_dict(
                    kv=[
                        ("Type", "Child"),
                        ("ID", relation.ref_uid),
                        ("Role", relation.role),
                    ]
                )
            elif isinstance(relation, FileReference):
                entry = relation.g_file_entry
                item = SDMarkdownWriter._serialize_relation_dict(
                    kv=[
                        ("Type", "File"),
                        ("Path", entry.g_file_path),
                        ("Lines", entry.g_line_range),
                        ("Element", entry.element),
                        ("ID", entry.id),
                        ("Hash", entry.hash),
                    ]
                )
            else:
                continue
            if item is not None:
                item_lines.append(item)

        if not item_lines:
            return None
        return "\n".join(item_lines)

    @staticmethod
    def _serialize_relation_dict(
        kv: List[Tuple[str, Optional[str]]],
    ) -> Optional[str]:
        """
        Serialize one relation as a bullet-list dict item.

        Continuation lines are indented by 2 spaces (aligning with the first
        key character after the ``- `` marker) per SDOC-LLR-211.
        Optional key-value pairs with a None value are omitted.
        """
        pairs = [(k, v) for k, v in kv if v is not None]
        if len(pairs) == 0:
            return None

        lines: List[str] = []
        for i, (key, value) in enumerate(pairs):
            entry = f"**{key}**: `{value}`"
            prefix = "- " if i == 0 else "  "
            if i < len(pairs) - 1:
                lines.append(f"{prefix}{entry} \\")
            else:
                lines.append(f"{prefix}{entry}")
        return "\n".join(lines)

    @staticmethod
    def _serialize_text_node(
        node: SDocNode,
        line_width: Optional[int] = None,
        format_tables: bool = False,
    ) -> Optional[str]:
        statement_fields = node.ordered_fields_lookup.get("STATEMENT", None)
        if statement_fields is None or len(statement_fields) == 0:
            return None
        statement_value = SDMarkdownWriter._to_lf(
            statement_fields[0].get_text_value()
        ).strip("\n")
        if format_tables:
            statement_value = format_pipe_tables(statement_value)
        if line_width is not None:
            statement_value = wrap_md_text(statement_value, line_width)
        # The Markdown reader rejects two or more consecutive empty lines
        # outside code blocks and blockquotes.
        statement_value = SDMarkdownReader.collapse_redundant_empty_lines(
            statement_value
        )

        # When the grammar's TEXT element declares a MID field, emit
        # **Type**: TEXT \ **MID**: <mid> before the statement body so that
        # the TEXT node's machine identifier is preserved across read/write cycles.
        document = node.get_document()
        if document is not None and document.grammar is not None:
            grammar = assert_cast(document.grammar, DocumentGrammar)
            text_element = grammar.elements_by_type.get("TEXT", None)
            if (
                text_element is not None
                and "MID" in text_element.fields_map
                and not grammar.is_default
            ):
                existing_mid_fields = node.ordered_fields_lookup.get(
                    "MID", None
                )
                if existing_mid_fields:
                    mid_str = existing_mid_fields[0].get_text_value()
                else:
                    mid_str = str(node.reserved_mid)
                meta_block = SDMarkdownWriter._serialize_meta_fields(
                    [("Type", "TEXT"), ("MID", mid_str)]
                )
                if len(statement_value) > 0:
                    return f"{meta_block}\n\n{statement_value}"
                return meta_block

        return statement_value

    @staticmethod
    def _serialize_meta_fields(
        fields: Sequence[Tuple[str, str]],
    ) -> str:
        lines: List[str] = []
        field_count = len(fields)
        for field_index, (field_name, field_value) in enumerate(fields):
            value = SDMarkdownWriter._meta_value_to_single_line(field_value)
            suffix = " \\" if field_index < field_count - 1 else ""
            lines.append(f"**{field_name}**: {value}{suffix}")
        return "\n".join(lines)

    @staticmethod
    def _serialize_content_fields(
        fields: Sequence[Tuple[str, str]],
        line_width: Optional[int] = None,
        format_tables: bool = False,
    ) -> str:
        output_blocks: List[str] = []
        for field_name, field_value in fields:
            output_blocks.append(
                SDMarkdownWriter._serialize_single_content_field(
                    field_name,
                    field_value,
                    line_width=line_width,
                    format_tables=format_tables,
                )
            )
        return "\n\n".join(output_blocks)

    # Lines that start with a Markdown structural element: these cannot follow
    # a field name on the same line, so they force the block format.
    _MD_BLOCK_START_RE = re.compile(
        r"^("
        r"[-*+] "  # Unordered list.
        r"|\d+[.)]\s"  # Ordered list.
        r"|#{1,6} "  # ATX heading.
        r"|`{3}"  # Fenced code block.
        r"|~{3}"  # Fenced code block (tilde).
        r"|>"  # Blockquote.
        r"|\|"  # Table cell.
        r"|\s"  # Indented block.
        r")"
    )

    @staticmethod
    def _serialize_single_content_field(
        field_name: str,
        field_value: str,
        line_width: Optional[int] = None,
        format_tables: bool = False,
    ) -> str:
        normalized_value = SDMarkdownWriter._to_lf(field_value).strip("\n")
        if format_tables:
            normalized_value = format_pipe_tables(normalized_value)
        if line_width is not None:
            normalized_value = wrap_md_text(normalized_value, line_width)
        # The Markdown reader rejects two or more consecutive empty lines
        # outside code blocks and blockquotes.
        normalized_value = SDMarkdownReader.collapse_redundant_empty_lines(
            normalized_value
        )
        if len(normalized_value) == 0:
            return f"**{field_name}**:"
        use_block = SDMarkdownWriter._is_multi_paragraph(
            normalized_value
        ) or SDMarkdownWriter._MD_BLOCK_START_RE.match(normalized_value)
        if use_block:
            return f"**{field_name}**:\n\n{normalized_value}"
        return f"**{field_name}**: {normalized_value}"

    @staticmethod
    def _meta_value_to_single_line(field_value: str) -> str:
        normalized = SDMarkdownWriter._to_lf(field_value)
        return re.sub(r"\s*\n\s*", " ", normalized).strip()

    @staticmethod
    def _is_multi_paragraph(field_value: str) -> bool:
        return re.search(r"\n[ \t]*\n", field_value) is not None

    @staticmethod
    def _to_lf(value: str) -> str:
        return value.replace("\r\n", "\n").replace("\r", "\n")


class MarkdownGrammarWriter:
    @staticmethod
    def write(grammar: DocumentGrammar) -> str:
        output_blocks: List[str] = ["# StrictDoc Markdown Grammar"]

        for element in grammar.elements:
            element_lines = [f"## Element: {element.tag}"]
            element_properties: List[Tuple[str, str]] = []
            if element.property_is_composite is not None:
                element_properties.append(
                    (
                        "Composite",
                        "True" if element.property_is_composite else "False",
                    )
                )
            if element.property_prefix is not None:
                element_properties.append(("Prefix", element.property_prefix))
            if element.property_view_style is not None:
                element_properties.append(
                    ("View style", element.property_view_style)
                )
            if len(element_properties) > 0:
                element_lines.append(
                    MarkdownGrammarWriter._serialize_properties(
                        element_properties
                    )
                )

            element_lines.extend(
                MarkdownGrammarWriter._serialize_field(field)
                for field in element.fields
            )

            if len(element.relations) > 0:
                relation_blocks = [
                    MarkdownGrammarWriter._serialize_relation(relation)
                    for relation in element.relations
                ]
                element_lines.append(
                    "### Relations\n\n" + "\n\n".join(relation_blocks)
                )

            output_blocks.append("\n\n".join(element_lines))

        return "\n\n".join(output_blocks) + "\n"

    @staticmethod
    def write_to_file(grammar: DocumentGrammar, file_path: str) -> None:
        with Path(file_path).open("w", encoding="utf8") as output_file:
            output_file.write(MarkdownGrammarWriter.write(grammar))

    @staticmethod
    def _serialize_field(field: GrammarElementFieldType) -> str:
        field_properties = [
            ("Type", MarkdownGrammarWriter._serialize_field_type(field)),
            ("Required", "True" if field.required else "False"),
        ]
        if field.human_title is not None:
            field_properties.insert(1, ("Human title", field.human_title))
        return (
            f"### Field: {field.title}\n\n"
            + MarkdownGrammarWriter._serialize_properties(field_properties)
        )

    @staticmethod
    def _serialize_field_type(field: GrammarElementFieldType) -> str:
        if field.gef_type == RequirementFieldType.SINGLE_CHOICE:
            assert isinstance(field, GrammarElementFieldSingleChoice)
            return f"SingleChoice({', '.join(field.options)})"
        if field.gef_type == RequirementFieldType.MULTIPLE_CHOICE:
            assert isinstance(field, GrammarElementFieldMultipleChoice)
            return f"MultipleChoice({', '.join(field.options)})"
        return field.gef_type

    @staticmethod
    def _serialize_relation(relation: GrammarElementRelationType) -> str:
        output = f"#### Relation: {relation.relation_type}"
        properties: List[Tuple[str, str]] = []
        if relation.relation_role is not None:
            properties.append(("Role", relation.relation_role))
        if relation.reverse_relation_role is not None:
            properties.append(("Reverse role", relation.reverse_relation_role))
        if len(properties) > 0:
            output += "\n\n" + MarkdownGrammarWriter._serialize_properties(
                properties
            )
        return output

    @staticmethod
    def _serialize_properties(fields: List[Tuple[str, str]]) -> str:
        return "\n".join(
            f"**{field_name}**: {field_value}"
            for field_name, field_value in fields
        )
