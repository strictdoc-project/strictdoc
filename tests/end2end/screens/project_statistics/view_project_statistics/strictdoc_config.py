from strictdoc.core.project_config import ProjectConfig


def create_config() -> ProjectConfig:
    return ProjectConfig(
        project_features=[
            "PROJECT_STATISTICS_SCREEN",
            "SEARCH",
        ],
    )
