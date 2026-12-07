from strictdoc.core.feature import Feature, FeatureContext

# The methods below import the screen code on first use, so that a project
# without this feature does not load it.


class ChoiceStatisticsFeature(Feature):
    HANDLE = "CHOICE_STATISTICS_SCREEN"

    @staticmethod
    def supports_export() -> bool:
        return True

    def export(self, context: FeatureContext) -> None:
        from strictdoc.features.choice_statistics.screen import (  # noqa: PLC0415
            render_choice_statistics_screen,
        )

        render_choice_statistics_screen(
            project_config=context.project_config,
            traceability_index=context.traceability_index,
            html_templates=context.html_templates,
        )

    @staticmethod
    def supports_server() -> bool:
        return True

    def screen_filename(self) -> str:
        return "choice_statistics.html"

    def render_screen(self, context: FeatureContext) -> None:
        from strictdoc.features.choice_statistics.screen import (  # noqa: PLC0415
            render_choice_statistics_screen,
        )

        render_choice_statistics_screen(
            project_config=context.project_config,
            traceability_index=context.traceability_index,
            html_templates=context.html_templates,
        )

    def screen_icon(self) -> str:
        return "features/choice_statistics/ico16_choice_statistics.svg"
