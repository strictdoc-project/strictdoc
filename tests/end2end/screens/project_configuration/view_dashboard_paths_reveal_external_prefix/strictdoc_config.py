from strictdoc.core.project_config import ProjectConfig


def create_config() -> ProjectConfig:
    return ProjectConfig(
        custom_css_path="custom.css",
        favicon_path="favicon.svg",
    )
