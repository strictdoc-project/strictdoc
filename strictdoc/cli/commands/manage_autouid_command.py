import argparse
import sys
from typing import Dict, Optional

from strictdoc.backend.markdown.markdown_format import MarkdownFormat
from strictdoc.backend.sdoc.errors.document_tree_error import DocumentTreeError
from strictdoc.backend.sdoc.models.document import SDocDocument
from strictdoc.backend.sdoc.models.document_grammar import DocumentGrammar
from strictdoc.backend.sdoc.models.grammar_element import GrammarElement
from strictdoc.backend.sdoc.models.node import SDocNode
from strictdoc.backend.sdoc.writer import SDWriter
from strictdoc.backend.sdoc_source_code.marker_writer import MarkerWriter
from strictdoc.backend.sdoc_source_code.models.source_file_info import (
    SourceFileTraceabilityInfo,
)
from strictdoc.backend.sdoc_source_code.source_writer import SourceWriter
from strictdoc.cli.base_command import BaseCLICommand, CLIValidationError
from strictdoc.cli.commands.manage_autouid_config import (
    ManageAutoUIDCLICommandConfig,
)
from strictdoc.core.analyzers.document_stats import (
    DocumentStats,
    DocumentTreeStats,
)
from strictdoc.core.analyzers.document_uid_analyzer import DocumentUIDAnalyzer
from strictdoc.core.project_config import ProjectConfig, ProjectConfigLoader
from strictdoc.core.traceability_index import TraceabilityIndex
from strictdoc.core.traceability_index_builder import TraceabilityIndexBuilder
from strictdoc.helpers.cast import assert_cast
from strictdoc.helpers.parallelizer import Parallelizer
from strictdoc.helpers.sha256 import get_random_sha256, get_sha256, is_sha256
from strictdoc.helpers.string import (
    create_safe_acronym,
)


def generate_code_hash(
    *, project: bytes, file_path: bytes, instance: bytes, code: bytes
) -> bytes:
    """
    Generate hash for drift detection as suggested by Linux kernel requirements template:

    "${PROJECT}${FILE_PATH}${INSTANCE}${CODE}" | sha256sum".
    """

    assert isinstance(project, bytes)
    assert isinstance(file_path, bytes)
    assert isinstance(instance, bytes)
    assert isinstance(code, bytes)

    hash_input = project + file_path + instance + code
    return bytes(get_sha256(hash_input), encoding="utf8")


class ManageAutoUIDCLICommand(BaseCLICommand):
    HELP = "Generates missing requirements UIDs automatically."
    DETAILED_HELP = """\
This command generates missing requirement UID automatically.
The UIDs are generated based on the nearest section PREFIX (if provided) or
the document's PREFIX (if provided or "REQ-" by default).
"""

    @classmethod
    def add_arguments(cls, parser: argparse.ArgumentParser) -> None:
        command_parser_auto_uid = parser

        command_parser_auto_uid.add_argument(
            "input_path",
            type=str,
            help="Path to the project tree.",
        )
        command_parser_auto_uid.add_argument(
            "--include-sections",
            action="store_true",
            help=(
                "By default, the command only generates the UID for "
                "requirements. This option enables the generation of UID for "
                "sections."
            ),
        )
        parser.add_argument(
            "--config",
            type=str,
            help="Path to the StrictDoc TOML config file.",
        )

    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.config: ManageAutoUIDCLICommandConfig = (
            ManageAutoUIDCLICommandConfig(**vars(args))
        )

    def run(self, parallelizer: Parallelizer) -> None:  # noqa: ARG002
        """
        @relation(SDOC-SRS-85, scope=function)
        """

        manage_config: ManageAutoUIDCLICommandConfig = self.config
        try:
            manage_config.validate()
        except CLIValidationError as exception_:
            raise exception_

        project_config = ProjectConfigLoader.load_using_manage_autouid_config(
            manage_config
        )

        try:
            traceability_index: TraceabilityIndex = (
                TraceabilityIndexBuilder.create(
                    project_config=project_config,
                    parallelizer=parallelizer,
                )
            )
        except DocumentTreeError as exc:
            print(exc.to_print_message())  # noqa: T201
            sys.exit(1)

        document_tree_stats: DocumentTreeStats = (
            DocumentUIDAnalyzer.analyze_document_tree(
                traceability_index, project_config=project_config
            )
        )

        if project_config.autouuid_include_sections:
            document_stats_: DocumentStats
            for document_stats_ in document_tree_stats.single_document_stats:
                document_acronym = create_safe_acronym(
                    document_stats_.document.title
                )
                for section in document_stats_.sections_without_uid:
                    auto_uid = document_tree_stats.get_auto_section_uid(
                        document_acronym, section
                    )
                    section.reserved_uid = auto_uid

        for (
            prefix,
            prefix_requirements,
        ) in document_tree_stats.requirements_per_prefix.items():
            next_number = document_tree_stats.get_next_requirement_uid_number(
                prefix
            )

            for requirement in prefix_requirements.requirements_no_uid:
                requirement_document: SDocDocument = assert_cast(
                    requirement.get_document(), SDocDocument
                )
                requirement_grammar: DocumentGrammar = assert_cast(
                    requirement_document.grammar, DocumentGrammar
                )
                requirement_grammar_element: GrammarElement = (
                    requirement_grammar.elements_by_type[requirement.node_type]
                )
                requirement_uid = (
                    project_config.resolve_custom_node_uid(
                        prefix,
                        next_number,
                        node=requirement,
                        grammar_element=requirement_grammar_element,
                        document=requirement_document,
                        traceability_index=traceability_index,
                    )
                    or f"{prefix}{next_number}"
                )
                requirement.set_field_value(
                    field_name="UID",
                    form_field_index=0,
                    value=requirement_uid,
                )
                next_number += 1

        for (
            trace_info_
        ) in traceability_index.get_file_traceability_index().trace_infos:
            ManageAutoUIDCLICommand._rewrite_source_file(
                trace_info_,
                project_config,
                traceability_index=traceability_index,
            )

        for document in traceability_index.document_tree.document_list:
            assert document.meta is not None

            # Documents generated from JUnit XML, Gcov JSON, or source code
            # comments must not be written back.
            if document.autogen:
                continue

            document_filename = document.meta.document_filename
            if document_filename.endswith(".sdoc"):
                document_content = SDWriter(project_config).write(document)
                with open(
                    document.meta.input_doc_full_path, "w", encoding="utf8"
                ) as output_file:
                    output_file.write(document_content)
            elif document_filename.endswith(
                tuple(MarkdownFormat.read_extensions())
            ):
                from strictdoc.backend.markdown.writer import (  # noqa: PLC0415
                    SDMarkdownWriter,
                )

                SDMarkdownWriter.write_to_file(
                    document, line_width=project_config.document_line_width
                )

    @staticmethod
    def _rewrite_source_file(
        trace_info: SourceFileTraceabilityInfo,
        project_config: ProjectConfig,
        traceability_index: TraceabilityIndex,
    ) -> None:
        """
        NOTE: This updates:
              - The links in graph database.
              - The source code with the new calculated value.
              This DOES NOT update MID in the search index built for each
              document in SDocDocument.build_search_index(). The assumption is
              that the search index is not used by the 'manage autouid' command,
              so updating of the document search indexes can be skipped.
        """

        assert trace_info.source_file is not None
        # FIXME: These conditions for skipping the writes may be insufficient.
        if (
            not trace_info.source_file.in_doctree_source_file_rel_path_posix.endswith(
                ".c"
            )
            or not trace_info.source_file.is_referenced
        ):
            return

        with open(trace_info.source_file.full_path, "rb") as source_file_:
            file_bytes = source_file_.read()

        field_remapped_mid = "MID"

        relevant_source_node_config = (
            project_config.get_relevant_source_nodes_entry(
                trace_info.source_file.in_doctree_source_file_rel_path_posix
            )
        )
        if relevant_source_node_config is not None:
            field_remapped_mid = (
                relevant_source_node_config.sdoc_to_source_map.get("MID", "MID")
            )

        file_rewrites = {}
        for source_node_ in trace_info.source_nodes:
            function = source_node_.function
            if function is None or function.code_byte_range is None:
                continue

            # Not all source readers create rewritable byte ranges. There is
            # nothing to rewrite for such nodes. Skipping them here.
            if source_node_.comment_byte_range is None:
                continue

            if field_remapped_mid not in source_node_.fields:
                continue

            node_rewrites: Dict[str, bytes] = {}

            # If the source node has the MID (SPDX-REQ-ID), but it is not yet a
            # valid SHA256 identifier, create one and patch the node.
            existing_req_id = source_node_.fields[field_remapped_mid]
            if not is_sha256(existing_req_id):
                hash_spdx_id_str = get_random_sha256()
                hash_spdx_id = bytes(hash_spdx_id_str, encoding="utf8")

                if (sdoc_node_ := source_node_.sdoc_node) is not None:
                    traceability_index.update_node_mid(
                        sdoc_node_, hash_spdx_id_str
                    )
                node_rewrites[field_remapped_mid] = hash_spdx_id

                patched_node = MarkerWriter().write(
                    source_node_,
                    rewrites=node_rewrites,
                    comment_file_bytes=file_bytes[
                        source_node_.comment_byte_range.start : source_node_.comment_byte_range.end
                    ],
                )
                file_rewrites[source_node_] = patched_node

            # If a source node has no sidecar SDoc node attached, there is
            # nothing else to do.
            if source_node_.sdoc_node is None:
                continue

            #
            # The following is only applicable to the Linux Kernel Requirements
            # Template proposal:
            #
            # Generate HASH field if it is not present. The HASH field is only
            # generated for SDoc nodes, the source code nodes are not modified.
            #
            sdoc_node: SDocNode = source_node_.sdoc_node

            existing_req_hash: Optional[str] = None
            if "HASH" in sdoc_node.ordered_fields_lookup:
                hash_field = sdoc_node.get_field_by_name("HASH")
                existing_req_hash = hash_field.get_text_value()

            if existing_req_hash is None or not is_sha256(existing_req_hash):
                # FILE_PATH: The file the code resides in, relative to the root of the project repository.
                file_path = bytes(
                    trace_info.source_file.in_doctree_source_file_rel_path_posix,
                    encoding="utf8",
                )

                # INSTANCE:	The requirement template instance, minus tags with hash strings.
                instance_bytes = bytearray()
                for (
                    field_name_,
                    field_values_,
                ) in sdoc_node.ordered_fields_lookup.items():
                    if field_name_ in ("MID", "HASH"):
                        continue
                    for field_value_ in field_values_:
                        instance_bytes += bytes(
                            field_value_.get_text_value(), encoding="utf8"
                        )

                # CODE: The code that the node hash applies to.
                code = file_bytes[
                    function.code_byte_range.start : function.code_byte_range.end
                ]

                # This is important for Windows. Otherwise, the hash key will be calculated incorrectly.
                instance_bytes = instance_bytes.replace(b"\r\n", b"\n")
                code = code.replace(b"\r\n", b"\n")

                hash_spdx_hash = generate_code_hash(
                    project=bytes(
                        project_config.project_title, encoding="utf8"
                    ),
                    file_path=file_path,
                    instance=bytes(instance_bytes),
                    code=code,
                )
                hash_spdx_hash_str = hash_spdx_hash.decode("utf8")
                sdoc_node.set_field_value(
                    field_name="HASH",
                    form_field_index=0,
                    value=hash_spdx_hash_str,
                )

        source_writer = SourceWriter()
        output_string = source_writer.write(
            trace_info, rewrites=file_rewrites, file_bytes=file_bytes
        )

        with open(trace_info.source_file.full_path, "wb") as source_file_:
            source_file_.write(output_string)
