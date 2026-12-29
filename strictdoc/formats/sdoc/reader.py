"""
@relation(SDOC-SRS-105, scope=file)
"""

import threading
from copy import copy
from typing import ClassVar, Optional, Tuple

from textx import TextXSemanticError, TextXSyntaxError, metamodel_from_str
from textx.metamodel import TextXMetaModel

from strictdoc.core.project_config import ProjectConfig
from strictdoc.formats.sdoc.grammar.grammar_builder import SDocGrammarBuilder
from strictdoc.formats.sdoc.models.constants import DOCUMENT_MODELS
from strictdoc.formats.sdoc.models.document import (
    SDocDocument,
)
from strictdoc.formats.sdoc.models.document_grammar import DocumentGrammar
from strictdoc.formats.sdoc.models.node import (
    SDocCompositeNode,
)
from strictdoc.formats.sdoc.pickle_cache import FileState, PickleCache
from strictdoc.formats.sdoc.processor import ParseContext, SDocParsingProcessor
from strictdoc.helpers.cast import assert_cast, assert_optional_cast
from strictdoc.helpers.exception import StrictDocException
from strictdoc.helpers.file_system import file_open_read_utf8
from strictdoc.helpers.string import strip_bom
from strictdoc.helpers.textx import drop_textx_meta


class SDReader:
    # All readers share one metamodel, which is built on the first parse, not
    # at import time. Every export imports this module. On an export without
    # changes, all documents come from the cache, and nothing is parsed. A
    # build at import time would add about 40 ms to such an export.
    #
    # The lock lets only one thread at a time build the metamodel, as the
    # import lock of Python did before. textX is not thread-safe while it
    # builds a metamodel, see SourceFileTraceabilityReader.
    _meta_model: ClassVar[Optional[TextXMetaModel]] = None
    _meta_model_lock: ClassVar[threading.Lock] = threading.Lock()

    @staticmethod
    def _get_meta_model() -> TextXMetaModel:
        with SDReader._meta_model_lock:
            if SDReader._meta_model is None:
                SDReader._meta_model = metamodel_from_str(
                    SDocGrammarBuilder.create_grammar(),
                    classes=DOCUMENT_MODELS,
                    use_regexp_group=True,
                )
            return SDReader._meta_model

    @staticmethod
    def _read(
        input_string: str,
        file_path: Optional[str] = None,
    ) -> Tuple[SDocDocument, ParseContext]:
        input_string = strip_bom(input_string)

        parse_context = ParseContext(path_to_sdoc_file=file_path)
        processor = SDocParsingProcessor(parse_context=parse_context)
        meta_model = SDReader._get_meta_model()
        meta_model.register_obj_processors(processor.get_default_processors())

        try:
            document: SDocDocument = meta_model.model_from_str(
                input_string, file_name=file_path
            )
        except (TextXSyntaxError, TextXSemanticError) as syntax_error_:
            msg = (
                f"Could not parse file: "
                f"{file_path}. "
                f"Error: {syntax_error_.__class__.__name__}: {syntax_error_}"
            )
            raise StrictDocException(msg) from syntax_error_

        parse_context.document_reference.set_document(document)
        document.ng_has_requirements = parse_context.document_has_requirements

        return document, parse_context

    @staticmethod
    def read(
        input_string: str,
        file_path: Optional[str] = None,
    ) -> SDocDocument:
        document, _ = SDReader.read_with_parse_context(input_string, file_path)
        return document

    @staticmethod
    def read_with_parse_context(
        input_string: str,
        file_path: Optional[str] = None,
    ) -> Tuple[SDocDocument, ParseContext]:
        document, parse_context = SDReader._read(input_string, file_path)

        SDReader.fixup_composite_requirements(document)

        return document, parse_context

    @staticmethod
    def read_from_cache(
        file_path: str, project_config: ProjectConfig
    ) -> Optional[SDocDocument]:
        """
        Return the document from the cache.

        Return None if the cache has no up-to-date entry for the file.
        """
        cached_content: Optional[SDocDocument] = assert_optional_cast(
            PickleCache.read_from_cache(file_path, project_config, "sdoc"),
            SDocDocument,
        )
        return cached_content

    def read_from_file(
        self, file_path: str, project_config: ProjectConfig
    ) -> SDocDocument:
        """
        Parse a provided .sdoc file and convert it into a Document object.
        """

        cached_document = SDReader.read_from_cache(file_path, project_config)
        if cached_document is not None:
            return cached_document

        file_state: FileState = PickleCache.get_file_state(file_path)
        with file_open_read_utf8(file_path) as file:
            sdoc_content = file.read()

        sdoc, parse_context = self.read_with_parse_context(
            sdoc_content,
            file_path=file_path,
        )

        sdoc.fragments_from_files = parse_context.fragments_from_files

        # Workaround:
        # ProcessPoolExecutor doesn't work because of non-picklable parts
        # of textx. The offending fields are stripped down because they
        # are not used anyway.
        drop_textx_meta(sdoc)

        # @relation(SDOC-SRS-155, scope=range_start)
        sdoc.build_search_index()
        # @relation(SDOC-SRS-155, scope=range_end)

        PickleCache.save_to_cache(
            sdoc, file_path, project_config, "sdoc", file_state
        )

        return sdoc

    @staticmethod
    def fixup_composite_requirements(sdoc: SDocDocument) -> None:
        for _, node_ in enumerate(copy(sdoc.section_contents)):
            if isinstance(node_, SDocCompositeNode):
                SDReader.migration_sections_grammar(sdoc)
                break

    @staticmethod
    def migration_sections_grammar(sdoc: SDocDocument) -> None:
        grammar: DocumentGrammar = assert_cast(sdoc.grammar, DocumentGrammar)
        section_element_exists = any(
            element_.tag == "SECTION" for element_ in grammar.elements
        )
        if not section_element_exists:
            grammar.update_with_elements(
                [
                    DocumentGrammar.create_default_section_element(
                        grammar, enable_mid=sdoc.config.enable_mid or False
                    ),
                    *grammar.elements,
                ]
            )
