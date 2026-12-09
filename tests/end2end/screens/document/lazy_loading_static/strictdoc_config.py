from strictdoc.core.project_config import ProjectConfig


def create_config() -> ProjectConfig:
    return ProjectConfig(
        project_title="Lazy Loading Static Export Test",
        lazy_document_loading_threshold=10,
    )
