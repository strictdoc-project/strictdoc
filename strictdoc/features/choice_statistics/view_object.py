"""
Provide the choice statistics to the feature templates.

@relation(SDOC-SRS-219, scope=file)
"""

from dataclasses import dataclass
from typing import List

from markupsafe import Markup

from strictdoc import __version__
from strictdoc.core.document_tree import DocumentTree
from strictdoc.core.document_tree_iterator import DocumentTreeIterator
from strictdoc.core.project_config import ProjectConfig
from strictdoc.core.traceability_index import TraceabilityIndex
from strictdoc.features.choice_statistics.models import ChoiceFieldStatistics
from strictdoc.helpers.cast import assert_cast
from strictdoc.html.html_templates import JinjaEnvironment
from strictdoc.html.renderers.link_renderer import LinkRenderer

# Number of distinct colors for the option segments of the distribution bar.
# The CSS defines one color per index.
CHOICE_STATISTICS_COLOR_COUNT = 8


@dataclass
class ChoiceStatisticsViewObject:
    def __init__(
        self,
        *,
        traceability_index: TraceabilityIndex,
        project_config: ProjectConfig,
        link_renderer: LinkRenderer,
        field_statistics: List[ChoiceFieldStatistics],
    ) -> None:
        self.traceability_index: TraceabilityIndex = traceability_index
        self.project_config: ProjectConfig = project_config
        self.link_renderer: LinkRenderer = link_renderer
        self.field_statistics: List[ChoiceFieldStatistics] = field_statistics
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
            "features/choice_statistics/index.jinja",
            view_object=self,
        )

    def render_static_url(self, url: str) -> Markup:
        # The static file names come from the templates and the project config.
        return Markup(self.link_renderer.render_static_url(url))  # noqa: S704

    def render_url(self, url: str) -> Markup:
        # LinkRenderer.render_url() escapes the URL.
        return Markup(self.link_renderer.render_url(url))  # noqa: S704

    @staticmethod
    def get_color_index(option_index: int) -> int:
        return option_index % CHOICE_STATISTICS_COLOR_COUNT

    @staticmethod
    def get_percentage(count: int, total: int) -> str:
        if total == 0:
            return "0"
        return f"{100 * count / total:.1f}".rstrip("0").rstrip(".")
