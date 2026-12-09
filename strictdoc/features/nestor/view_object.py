# pragma: no cover file
from dataclasses import dataclass
from typing import TYPE_CHECKING, Optional

from strictdoc import __version__
from strictdoc.core.document_tree import DocumentTree
from strictdoc.core.document_tree_iterator import DocumentTreeIterator
from strictdoc.core.document_type import DocumentType
from strictdoc.core.project_config import ProjectConfig
from strictdoc.core.traceability_index import TraceabilityIndex
from strictdoc.formats.sdoc.models.document_view import DocumentView
from strictdoc.helpers.cast import assert_cast
from strictdoc.html.html_templates import HTMLTemplates, JinjaEnvironment
from strictdoc.html.renderers.link_renderer import LinkRenderer
from strictdoc.html.renderers.markup_renderer import MarkupRenderer

if TYPE_CHECKING:
    from strictdoc.formats.sdoc.models.document import SDocDocument


@dataclass
class NestorViewObject:
    def __init__(
        self,
        *,
        traceability_index: TraceabilityIndex,
        project_config: ProjectConfig,
        templates: HTMLTemplates,
        path_to_json: str,
    ) -> None:
        self.traceability_index: TraceabilityIndex = traceability_index
        self.project_config: ProjectConfig = project_config
        self.templates: HTMLTemplates = templates
        self.path_to_json: str = path_to_json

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

    def render_screen(self, jinja_environment: JinjaEnvironment) -> str:
        return jinja_environment.render_template_as_markup(
            "features/nestor/index.jinja", view_object=self
        )

    def render_static_url(self, url: str) -> str:
        return self.link_renderer.render_static_url(url)

    def get_document_level(self) -> int:
        if self.document is None:
            return 0
        return assert_cast(self.document.ng_level, int)
