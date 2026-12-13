"""
@relation(SDOC-SRS-155, scope=file)
"""

import posixpath
import re
from dataclasses import dataclass
from typing import Iterator, List, Optional, Union

from markupsafe import Markup

from strictdoc import __version__
from strictdoc.core.document_tree import DocumentTree
from strictdoc.core.document_tree_iterator import DocumentTreeIterator
from strictdoc.core.document_type import DocumentType
from strictdoc.core.file_system.file_tree import FileOrFolderEntry
from strictdoc.core.file_system.source_tree import SourceFile
from strictdoc.core.project_config import ProjectConfig
from strictdoc.core.traceability_index import TraceabilityIndex
from strictdoc.formats.sdoc.models.anchor import Anchor
from strictdoc.formats.sdoc.models.document import SDocDocument
from strictdoc.formats.sdoc.models.document_view import DocumentView
from strictdoc.formats.sdoc.models.model import (
    SDocDocumentIF,
    SDocExtendedElementIF,
    SDocNodeIF,
)
from strictdoc.formats.sdoc.models.node import SDocNode
from strictdoc.helpers.cast import assert_cast
from strictdoc.html.html_templates import HTMLTemplates, JinjaEnvironment
from strictdoc.html.renderers.link_renderer import LinkRenderer
from strictdoc.html.renderers.markup_renderer import MarkupRenderer

# Matches the start of an <img> tag whose src is a relative path, i.e. not
# absolute, not a URL with a scheme (http:, data:, ...) and not an anchor.
RELATIVE_IMG_SRC_REGEX = re.compile(
    r'(<img\b[^>]*?\bsrc=")(?![a-zA-Z][a-zA-Z0-9+.-]*:|/|#)'
)


@dataclass
class SearchScreenViewObject:
    def __init__(
        self,
        *,
        traceability_index: TraceabilityIndex,
        project_config: ProjectConfig,
        templates: HTMLTemplates,
        search_results: List[SDocExtendedElementIF],
        search_value: str,
        error: Optional[str],
    ) -> None:
        self.traceability_index: TraceabilityIndex = traceability_index
        self.project_config: ProjectConfig = project_config
        self.templates: HTMLTemplates = templates
        self.search_results: List[SDocExtendedElementIF] = search_results
        self.search_value: str = search_value
        self.error: Optional[str] = error

        link_renderer = LinkRenderer(
            root_path="", static_path=project_config.dir_for_sdoc_assets
        )
        markup_renderer = MarkupRenderer.create(
            markup="RST",
            traceability_index=traceability_index,
            link_renderer=link_renderer,
            html_templates=templates,
            config=project_config,
            context_document=None,
        )

        self.link_renderer: LinkRenderer = link_renderer
        self.markup_renderer: MarkupRenderer = markup_renderer
        self.document_tree_iterator: DocumentTreeIterator = (
            DocumentTreeIterator(
                assert_cast(traceability_index.document_tree, DocumentTree)
            )
        )
        self.is_running_on_server: bool = project_config.is_running_on_server
        self.strictdoc_version = __version__
        self.current_view = DocumentView.create_default(None).views[0]
        self.document_type: DocumentType = DocumentType.DOCUMENT
        self.link_document_type: DocumentType = DocumentType.DOCUMENT
        self.document: Optional[SDocDocument] = None

    def get_document_level(self) -> int:
        return 0

    def render_truncated_node_statement(self, node: SDocNode) -> Markup:
        statement = self.markup_renderer.render_truncated_node_statement(
            self.document_type, node
        )
        # Image paths such as "_assets/picture.png" are relative to the node's
        # document, but the Search screen is at the root of the project tree.
        document = node.get_parent_or_including_document()
        assert document.meta is not None
        document_folder = posixpath.dirname(document.meta.get_html_doc_link())
        if len(document_folder) == 0:
            return statement
        # The statement is HTML. The regex only rewrites image src paths.
        return Markup(  # noqa: S704
            RELATIVE_IMG_SRC_REGEX.sub(
                lambda match_: f"{match_.group(1)}{document_folder}/",
                statement,
            )
        )

    def render_screen(self, jinja_environment: JinjaEnvironment) -> Markup:
        return jinja_environment.render_template_as_markup(
            "features/search/index.jinja", view_object=self
        )

    def is_empty_tree(self) -> bool:
        return self.document_tree_iterator.is_empty_tree()

    def iterator_files_first(self) -> Iterator[FileOrFolderEntry]:
        yield from self.document_tree_iterator.iterator_files_first()

    def render_url(self, url: str) -> Markup:
        # LinkRenderer.render_url() escapes the URL.
        return Markup(self.link_renderer.render_url(url))  # noqa: S704

    def render_static_url_with_prefix(self, url: str) -> str:
        return self.link_renderer.render_static_url_with_prefix(url)

    def render_node_link(
        self, incoming_link: Union[SDocDocument, SDocNode, Anchor]
    ) -> str:
        return self.link_renderer.render_node_link(
            incoming_link, None, DocumentType.DOCUMENT
        )

    def render_static_url(self, url: str) -> str:
        return self.link_renderer.render_static_url(url)

    def render_source_file_link_from_root_2(
        self, source_file: SourceFile
    ) -> str:
        # The link is the path of a source file of the project.
        return Markup(  # noqa: S704
            self.link_renderer.render_source_file_link_from_root_2(source_file)
        )

    def render_local_anchor(
        self, node: Union[Anchor, SDocNode, SDocDocument]
    ) -> str:
        return self.link_renderer.render_local_anchor(node)

    def render_issues(
        self,
        node: Union[SDocNodeIF, SDocDocumentIF],  # noqa: ARG002
        field: Optional[str] = None,  # noqa: ARG002
    ) -> str:
        """
        FIXME: It is not great that this method is called from here.
        """
        return ""
