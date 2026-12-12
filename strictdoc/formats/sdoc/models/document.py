"""
@relation(SDOC-SRS-98, SDOC-SRS-109, scope=file)
"""

import pickle
from collections import defaultdict
from typing import (
    TYPE_CHECKING,
    Dict,
    Generator,
    List,
    Optional,
    Set,
    Tuple,
)

from strictdoc.core.document_meta import DocumentMeta
from strictdoc.formats.sdoc.models.document_config import DocumentConfig
from strictdoc.formats.sdoc.models.document_grammar import (
    DocumentGrammar,
)
from strictdoc.formats.sdoc.models.document_view import DocumentView
from strictdoc.formats.sdoc.models.grammar_element import (
    GrammarElement,
    GrammarElementField,
    GrammarElementFieldMultipleChoice,
    GrammarElementFieldSingleChoice,
    GrammarElementFieldTag,
)
from strictdoc.formats.sdoc.models.model import (
    SDocDocumentFromFileIF,
    SDocDocumentIF,
    SDocElementIF,
    SDocNodeIF,
)
from strictdoc.formats.sdoc.models.node import (
    SDocNode,
    SDocNodeContext,
    SDocNodeField,
)
from strictdoc.helpers.auto_described import auto_described
from strictdoc.helpers.cast import assert_cast
from strictdoc.helpers.mid import MID
from strictdoc.helpers.ordered_set import OrderedSet
from strictdoc.helpers.string import tokenize

if TYPE_CHECKING:
    from strictdoc.formats.markdown.metadata_layout import (
        MarkdownMetadataLayout,
    )
    from strictdoc.formats.sdoc.document_reference import DocumentReference


SearchIndexData = Tuple[Dict[str, Tuple[str, ...]], Dict[str, Dict[str, str]]]


class SDocDocumentSearchIndex:
    """
    Search index of one document, pickled as one bytes object.

    Use case: static export with the document cache. The index maps each
    prefix and suffix of each token to the MIDs of the nodes that contain
    the token, so a document has thousands of entries. Unpickling these
    entries took most of the time of reading a document from the cache. But
    only the export of the static search index reads the index, and only
    when a document has changed. The index therefore pickles its data as one
    nested pickle, and unpickles the nested pickle on the first access to
    the data.

    The MIDs of an entry are a tuple, not a set. A tuple unpickles in about
    half the time of a set. Also, the garbage collector stops tracking a
    tuple of strings after the first collection, so the later collections
    and the exit of the process take less time.
    """

    def __init__(
        self,
        document_index: Dict[str, Tuple[str, ...]],
        map_nodes_by_mid: Dict[str, Dict[str, str]],
    ) -> None:
        self._data: Optional[SearchIndexData] = (
            document_index,
            map_nodes_by_mid,
        )
        self._pickled_data: Optional[bytes] = None

    @classmethod
    def create_empty(cls) -> "SDocDocumentSearchIndex":
        return SDocDocumentSearchIndex(document_index={}, map_nodes_by_mid={})

    @property
    def document_index(self) -> Dict[str, Tuple[str, ...]]:
        return self._get_data()[0]

    @property
    def map_nodes_by_mid(self) -> Dict[str, Dict[str, str]]:
        return self._get_data()[1]

    def _get_data(self) -> SearchIndexData:
        if self._data is None:
            assert self._pickled_data is not None
            self._data = pickle.loads(self._pickled_data)
        return self._data

    def __getstate__(self) -> Dict[str, bytes]:
        # A cold run pickles a document twice: for the cache, and for the
        # transfer from a worker process to the main process. The data does
        # not change after the index is built, so it is pickled only once.
        if self._pickled_data is None:
            self._pickled_data = pickle.dumps(
                self._data, pickle.HIGHEST_PROTOCOL
            )
        return {"pickled_data": self._pickled_data}

    def __setstate__(self, state: Dict[str, bytes]) -> None:
        # A cache entry from an earlier StrictDoc build has the fields of the
        # earlier search index class instead. pickle_load() treats an
        # AttributeError as a cache miss, so the document is parsed again.
        if "pickled_data" not in state:
            msg = "pickled_data"
            raise AttributeError(msg)
        self._data = None
        self._pickled_data = state["pickled_data"]


@auto_described
class SDocDocument(SDocDocumentIF):
    def __init__(
        self,
        *,
        mid: Optional[str],
        title: str,
        config: Optional[DocumentConfig],
        view: Optional[DocumentView],
        grammar: Optional[DocumentGrammar],
        section_contents: List[SDocElementIF],
        is_bundle_document: bool = False,
        autogen: bool = False,
    ) -> None:
        self.title: str = title
        self.reserved_title: str = title
        self.config: DocumentConfig = (
            config
            if config is not None
            else DocumentConfig.default_config(self)
        )
        self.view: DocumentView = (
            view if view is not None else DocumentView.create_default(self)
        )
        self.grammar: Optional[DocumentGrammar] = grammar
        self.section_contents: List[SDocElementIF] = section_contents

        self.is_bundle_document: bool = is_bundle_document

        self.fragments_from_files: List[SDocDocumentFromFileIF] = []

        self.ng_has_requirements = False

        self.meta: Optional[DocumentMeta] = None

        self.reserved_mid: MID = MID(mid) if mid is not None else MID.create()
        self.mid_permanent: bool = mid is not None
        self.included_documents: List[SDocDocumentIF] = []
        self.context: SDocNodeContext = SDocNodeContext()

        self.ng_including_document_reference: Optional[DocumentReference] = None
        self.ng_including_document_from_file: Optional[
            SDocDocumentFromFileIF
        ] = None

        self.search_index = SDocDocumentSearchIndex.create_empty()
        self.ng_source_content: Optional[str] = None
        # The Markdown reader records where the document metadata was in the
        # source file. The Markdown writer writes the metadata back to the
        # same place. None for a document that was not read from Markdown.
        self.ng_markdown_metadata_layout: Optional[MarkdownMetadataLayout] = (
            None
        )

        # Specifies whether a node is created from text or autogenerated, e.g.,
        # from a JUnit XML test report or from reading source file comments.
        # The SDoc writer uses this property to decide whether it shall write
        # autogenerated code to disk.
        self.autogen: bool = autogen

    def get_total_size(self) -> Tuple[int, int, int]:
        """
        Calculate the how many nodes a given document contains.

        The returned value is a tuple:
        (total nodes, normative nodes, non-normative nodes)
        """
        if self.section_contents is None or len(self.section_contents) == 0:
            return 0, 0, 0
        total_size = 0, 0, 0
        for node_ in self.section_contents:
            if isinstance(node_, SDocNode):
                node_total_size = node_.get_total_size()
                total_size = (
                    total_size[0] + node_total_size[0],
                    total_size[1] + node_total_size[1],
                    total_size[2] + node_total_size[2],
                )
        return total_size

    def iterate_nodes(
        self, element_type: Optional[str] = None
    ) -> Generator[SDocNodeIF, None, None]:
        """
        Iterate over all non-[TEXT] nodes in the document.

        If element_type is given, then only nodes of type `element_type` are
        returned. Otherwise, all element types are returned.
        """
        task_list: List[SDocElementIF] = list(self.section_contents)
        while task_list:
            node = task_list.pop(0)

            if isinstance(node, SDocDocumentFromFileIF):
                yield from node.iterate_nodes(element_type)

            if (
                isinstance(node, SDocNodeIF)
                and node.node_type != "TEXT"
                and (element_type is None or node.node_type == element_type)
            ):
                yield node

            task_list.extend(node.section_contents)

    def has_any_requirements(self) -> bool:
        return any(True for _ in self.iterate_nodes())

    def collect_options_for_tag(
        self, element_type: str, field_name: str
    ) -> List[str]:
        """
        Returns the list of existing options for a tag field in this document.
        """
        option_set: OrderedSet[str] = OrderedSet()

        for nodeif in self.iterate_nodes(element_type):
            node = assert_cast(nodeif, SDocNode)
            if field_name in node.ordered_fields_lookup:
                node_field = node.ordered_fields_lookup[field_name][0]
                field_value = node_field.get_text_value()
                if field_value:
                    options = [
                        option.strip()
                        for option in field_value.split(",")
                        if option.strip()
                    ]
                    for option in options:
                        option_set.add(option)

        return list(option_set)

    @property
    def uid(self) -> Optional[str]:
        return self.config.uid

    @property
    def is_root_included_document(self) -> bool:
        return self.document_is_included()

    def is_content_node(self) -> bool:
        return False

    def is_document_node(self) -> bool:
        return True

    @property
    def node_type(self) -> str:
        """
        This is used in UI only for included documents that are rendered as
        SECTIONS.
        """
        assert self.document_is_included()
        return "SECTION"

    def get_display_node_type(self) -> str:
        """
        This is only used for validation messages.
        """
        return "Document"

    def get_node_type_string(self) -> Optional[str]:
        return None

    def get_type_string(self) -> str:
        return "document" if not self.document_is_included() else "section"

    def get_debug_info(self) -> str:
        debug_components: List[str] = [f"TITLE = '{self.title}'"]
        if self.meta is not None:
            debug_components.append(
                f" ({self.meta.input_doc_rel_path.relative_path})"
            )
        return f"Document({', '.join(debug_components)})"

    def document_is_included(self) -> bool:
        if self.ng_including_document_reference is None:
            return False
        return self.ng_including_document_reference.get_document() is not None

    def get_including_document(self) -> Optional["SDocDocumentIF"]:
        if self.ng_including_document_reference is None:
            return None
        return self.ng_including_document_reference.get_document()

    def iterate_included_documents_depth_first(
        self,
    ) -> Generator["SDocDocumentIF", None, None]:
        for included_document_ in self.included_documents:
            yield included_document_
            yield from included_document_.iterate_included_documents_depth_first()

    @property
    def reserved_uid(self) -> Optional[str]:
        return self.config.uid

    def assign_meta(self, meta: DocumentMeta) -> None:
        assert isinstance(meta, DocumentMeta)
        self.meta = meta

    def has_any_nodes(self) -> bool:
        return len(self.section_contents) > 0

    def get_display_title(
        self,
        include_toc_number: bool = True,  # noqa: ARG002
    ) -> str:
        return self.title

    @property
    def ng_resolved_custom_level(self) -> Optional[str]:
        return None

    @property
    def requirement_prefix(self) -> str:
        return self.get_prefix()

    def get_prefix(self) -> str:
        return self.config.get_prefix()

    def get_prefix_for_new_node(self, node_type: str) -> Optional[str]:
        assert isinstance(node_type, str), node_type
        assert len(node_type), node_type

        grammar: DocumentGrammar = assert_cast(self.grammar, DocumentGrammar)
        element: GrammarElement = grammar.elements_by_type[node_type]
        if (element_prefix := element.property_prefix) is not None:
            if element_prefix == "None":
                return None
            return element_prefix

        return self.get_prefix()

    def enumerate_table_meta_field_titles(self) -> Generator[str, None, None]:
        assert self.grammar is not None
        assert self.grammar.elements is not None
        seen: Set[str] = set()
        for element in self.grammar.elements:
            for title in element.enumerate_table_meta_field_titles():
                if title not in seen:
                    seen.add(title)
                    yield title

    def enumerate_table_non_reserved_content_field_titles(
        self,
    ) -> Generator[str, None, None]:
        assert self.grammar is not None
        assert self.grammar.elements is not None
        seen: Set[str] = set()
        for element in self.grammar.elements:
            for (
                title
            ) in element.enumerate_table_non_reserved_content_field_titles():
                if title not in seen:
                    seen.add(title)
                    yield title

    def get_grammar_element_field_for(
        self, element_type: str, field_name: str
    ) -> GrammarElementField:
        """
        Returns the GrammarElementField for a field of a [element_type] in this document.
        """
        grammar: DocumentGrammar = assert_cast(self.grammar, DocumentGrammar)
        element: GrammarElement = grammar.elements_by_type[element_type]
        field: GrammarElementField = element.fields_map[field_name]
        return field

    def get_options_for_field(
        self, element_type: str, field_name: str
    ) -> List[str]:
        """
        Returns the list of valid options for a Single/MultiChoice field in this document.
        """
        field: GrammarElementField = self.get_grammar_element_field_for(
            element_type, field_name
        )

        if isinstance(
            field,
            (
                GrammarElementFieldSingleChoice,
                GrammarElementFieldMultipleChoice,
            ),
        ):
            return field.options

        if isinstance(field, GrammarElementFieldTag):
            return self.collect_options_for_tag(element_type, field_name)

        msg = f"Must not reach here: {field}"
        raise AssertionError(msg)

    def build_search_index(self) -> None:
        """
        Build a static search index for this document.

        @relation(SDOC-SRS-155, scope=function)
        """

        document_index = defaultdict(set)
        map_nodes_by_mid = {}

        from strictdoc.core.document_iterator import (  # noqa: PLC0415
            SDocDocumentIterator,
        )

        document_iterator = SDocDocumentIterator(self)

        for node, _ in document_iterator.all_content(
            print_fragments=False,
        ):
            if not isinstance(node, SDocNode):
                continue

            node_dict = {}

            node_dict["MID"] = node.reserved_mid.get_string_value()
            map_nodes_by_mid[node.reserved_mid.get_string_value()] = node_dict

            for (
                field_name_,
                field_values_,
            ) in node.ordered_fields_lookup.items():
                requirement_field: SDocNodeField = field_values_[0]
                requirement_field_value = requirement_field.get_text_value()

                node_dict[field_name_] = requirement_field_value

                tokens = set(tokenize(requirement_field_value))
                for token in tokens:
                    if len(token) > 1:
                        document_index[token].add(
                            node.reserved_mid.get_string_value()
                        )

                        for i in range(len(token)):
                            token_incremental = token[: i + 1]
                            document_index[token_incremental].add(
                                node.reserved_mid
                            )
                            token_deincremental = token[i:]
                            document_index[token_deincremental].add(
                                node.reserved_mid
                            )

        self.search_index = SDocDocumentSearchIndex(
            {token_: tuple(mids_) for token_, mids_ in document_index.items()},
            map_nodes_by_mid,
        )
