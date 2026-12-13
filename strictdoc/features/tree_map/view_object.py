"""
Provide tree map data to the feature template.

@relation(SDOC-SRS-157, scope=file)
"""

from dataclasses import dataclass

from markupsafe import Markup

from strictdoc import __version__
from strictdoc.core.document_tree import DocumentTree
from strictdoc.core.document_tree_iterator import DocumentTreeIterator
from strictdoc.core.project_config import ProjectConfig
from strictdoc.core.traceability_index import TraceabilityIndex
from strictdoc.features.tree_map.models import TreeMapData
from strictdoc.helpers.cast import assert_cast
from strictdoc.html.html_templates import JinjaEnvironment
from strictdoc.html.renderers.link_renderer import LinkRenderer


@dataclass
class TreeMapViewObject:
    def __init__(
        self,
        *,
        traceability_index: TraceabilityIndex,
        project_config: ProjectConfig,
        link_renderer: LinkRenderer,
        tree_map_data: TreeMapData,
    ) -> None:
        self.traceability_index: TraceabilityIndex = traceability_index
        self.project_config: ProjectConfig = project_config
        self.link_renderer: LinkRenderer = link_renderer
        # The JSON escapes &, < and > below, so it cannot end the script tag.
        self.tree_map_json: Markup = Markup(  # noqa: S704
            tree_map_data.to_json()
            .replace("&", "\\u0026")
            .replace("<", "\\u003c")
            .replace(">", "\\u003e")
        )
        self.document_tree_iterator: DocumentTreeIterator = (
            DocumentTreeIterator(
                assert_cast(traceability_index.document_tree, DocumentTree)
            )
        )
        self.is_running_on_server: bool = project_config.is_running_on_server
        self.strictdoc_version: str = __version__

    def get_document_level(self) -> int:
        return 0

    def render_screen(self, jinja_environment: JinjaEnvironment) -> Markup:
        return jinja_environment.render_template_as_markup(
            "features/tree_map/index.jinja",
            view_object=self,
        )

    def render_static_url(self, url: str) -> Markup:
        # The static file names come from the templates and the project config.
        return Markup(self.link_renderer.render_static_url(url))  # noqa: S704

    def render_url(self, url: str) -> Markup:
        # LinkRenderer.render_url() escapes the URL.
        return Markup(self.link_renderer.render_url(url))  # noqa: S704
