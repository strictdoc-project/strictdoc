from strictdoc.core.project_config import ProjectConfig, ProjectFeature


def create_config() -> ProjectConfig:
    return ProjectConfig(
        project_features=[
            ProjectFeature.MERMAID,
        ],
    )
