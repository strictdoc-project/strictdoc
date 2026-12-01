from strictdoc.core.project_config import ProjectConfig


def create_config() -> ProjectConfig:
    return ProjectConfig(
        project_title="Choice statistics test",
        project_features=["CHOICE_STATISTICS_SCREEN"],
    )
