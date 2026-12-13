import threading
from typing import ClassVar, Optional, Tuple

from textx import metamodel_from_str
from textx.metamodel import TextXMetaModel

from strictdoc.formats.sdoc.grammar.grammar_builder import SDocGrammarBuilder
from strictdoc.formats.sdoc.models.anchor import Anchor
from strictdoc.formats.sdoc.models.free_text import FreeTextContainer
from strictdoc.formats.sdoc.models.inline_link import InlineLink
from strictdoc.formats.sdoc.processor import ParseContext
from strictdoc.helpers.textx import drop_textx_meta


class SDFreeTextReader:
    # All readers share one metamodel. The first read builds the metamodel.
    # A build takes about 8 ms. A read of a short string takes about 0.2 ms.
    # The lock lets only one thread at a time build the metamodel. textX is not
    # thread-safe while it builds a metamodel, see SDReader.
    _meta_model: ClassVar[Optional[TextXMetaModel]] = None
    _meta_model_lock: ClassVar[threading.Lock] = threading.Lock()

    @staticmethod
    def _get_meta_model() -> TextXMetaModel:
        with SDFreeTextReader._meta_model_lock:
            if SDFreeTextReader._meta_model is None:
                SDFreeTextReader._meta_model = metamodel_from_str(
                    SDocGrammarBuilder.create_free_text_grammar(),
                    classes=[FreeTextContainer, InlineLink, Anchor],
                    use_regexp_group=True,
                )
            return SDFreeTextReader._meta_model

    @staticmethod
    def _read(
        input_string: str, file_path: Optional[str] = None
    ) -> Tuple[FreeTextContainer, ParseContext]:
        meta_model = SDFreeTextReader._get_meta_model()

        parse_context = ParseContext(file_path)

        document = meta_model.model_from_str(input_string, file_name=file_path)
        parse_context.document_reference.set_document(document)

        # Workaround:
        # ProcessPoolExecutor doesn't work because of non-picklable parts
        # of textx. The offending fields are stripped down because they
        # are not used anyway.
        drop_textx_meta(document)

        return document, parse_context

    @staticmethod
    def read(
        input_string: str, file_path: Optional[str] = None
    ) -> FreeTextContainer:
        assert isinstance(input_string, str), input_string
        document, _ = SDFreeTextReader._read(input_string, file_path)
        return document
