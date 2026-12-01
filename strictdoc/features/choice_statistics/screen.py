"""
Render the choice statistics screen.

@relation(SDOC-SRS-219, scope=file)
"""

import os
from pathlib import Path

from strictdoc.core.project_config import ProjectConfig
from strictdoc.core.traceability_index import TraceabilityIndex
from strictdoc.features.choice_statistics.generator import (
    ChoiceStatisticsGenerator,
)
from strictdoc.features.choice_statistics.view_object import (
    ChoiceStatisticsViewObject,
)
from strictdoc.html.html_templates import HTMLTemplates
from strictdoc.html.renderers.link_renderer import LinkRenderer


def render_choice_statistics_screen(
    *,
    project_config: ProjectConfig,
    traceability_index: TraceabilityIndex,
    html_templates: HTMLTemplates,
) -> None:
    field_statistics = ChoiceStatisticsGenerator.generate(
        traceability_index=traceability_index,
    )
    link_renderer = LinkRenderer(
        root_path="",
        static_path=project_config.dir_for_sdoc_assets,
    )
    view_object = ChoiceStatisticsViewObject(
        traceability_index=traceability_index,
        project_config=project_config,
        link_renderer=link_renderer,
        field_statistics=field_statistics,
    )
    document_content = view_object.render_screen(
        html_templates.jinja_environment()
    )
    output_path = os.path.join(
        project_config.export_output_html_root,
        "choice_statistics.html",
    )
    with Path(output_path).open("w", encoding="utf8") as output_file:
        output_file.write(document_content)
