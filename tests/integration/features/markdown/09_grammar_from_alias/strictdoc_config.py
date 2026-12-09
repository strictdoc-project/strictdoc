from strictdoc.core.project_config import ProjectConfig


def create_config() -> ProjectConfig:
    return ProjectConfig(
        grammars={
            "@requirements": "requirements.gra.md",
        },
    )
