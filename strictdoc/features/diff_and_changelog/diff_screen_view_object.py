"""
@relation(SDOC-SRS-111, scope=file)
"""

import urllib
from dataclasses import dataclass
from typing import List, Optional

from markupsafe import Markup

from strictdoc import __version__
from strictdoc.core.project_config import ProjectConfig
from strictdoc.html.html_templates import JinjaEnvironment
from strictdoc.html.renderers.link_renderer import LinkRenderer


@dataclass
class DiffScreenViewObject:
    def __init__(
        self,
        *,
        project_config: ProjectConfig,
        results: bool,
        left_revision: Optional[str],
        right_revision: Optional[str],
        error_message: Optional[str],
        tab: str,
    ) -> None:
        self.project_config: ProjectConfig = project_config
        self.results: bool = results
        self.left_revision: Optional[str] = left_revision
        self.right_revision: Optional[str] = right_revision
        # This screen (no results yet) never resolves tags, but form.jinja is
        # shared with DiffScreenResultsViewObject, so these must exist too.
        self.left_revision_tags: List[str] = []
        self.right_revision_tags: List[str] = []
        self.error_message: Optional[str] = error_message
        self.tab: str = tab

        link_renderer = LinkRenderer(
            root_path="", static_path=project_config.dir_for_sdoc_assets
        )
        self.link_renderer: LinkRenderer = link_renderer
        self.is_running_on_server: bool = project_config.is_running_on_server
        self.strictdoc_version = __version__

    def get_document_level(self) -> int:
        return 0

    @property
    def left_revision_urlencoded(self) -> str:
        return (
            urllib.parse.quote(self.left_revision)
            if self.left_revision is not None
            else ""
        )

    @property
    def right_revision_urlencoded(self) -> str:
        return (
            urllib.parse.quote(self.right_revision)
            if self.right_revision is not None
            else ""
        )

    def render_screen(self, jinja_environment: JinjaEnvironment) -> Markup:
        return jinja_environment.render_template_as_markup(
            "features/diff_and_changelog/index.jinja", view_object=self
        )

    def render_url(self, url: str) -> Markup:
        # LinkRenderer.render_url() escapes the URL.
        return Markup(self.link_renderer.render_url(url))  # noqa: S704

    def render_static_url(self, url: str) -> Markup:
        # The static file names come from the templates and the project config.
        return Markup(self.link_renderer.render_static_url(url))  # noqa: S704

    def render_static_url_with_prefix(self, url: str) -> str:
        return self.link_renderer.render_static_url_with_prefix(url)
