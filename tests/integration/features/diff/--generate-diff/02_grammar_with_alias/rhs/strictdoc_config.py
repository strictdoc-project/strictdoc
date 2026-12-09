from strictdoc.core.project_config import ProjectConfig


def create_config() -> ProjectConfig:
    return ProjectConfig(
        project_title="Test project",
        project_features=[
            "DIFF",
        ],
        grammars={
            "@my_grammar": "grammar.sgra",
        },
    )
