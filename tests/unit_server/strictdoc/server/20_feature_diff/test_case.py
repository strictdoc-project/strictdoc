"""
@relation(SDOC-SRS-111, scope=file)
"""

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from strictdoc.cli.commands.server_config import ServerCLICommandConfig
from strictdoc.core.project_config import ProjectConfig, ProjectConfigLoader
from strictdoc.server.app import create_app

PATH_TO_THIS_TEST_FOLDER = os.path.dirname(os.path.abspath(__file__))
PATH_TO_CONFIG = os.path.join(PATH_TO_THIS_TEST_FOLDER, "strictdoc_config.py")
assert Path(PATH_TO_CONFIG).exists()


@pytest.fixture(scope="module")
def project_config() -> ProjectConfig:
    server_config = ServerCLICommandConfig(
        debug=False,
        command="server",
        input_path=PATH_TO_THIS_TEST_FOLDER,
        output_path=os.path.join(PATH_TO_THIS_TEST_FOLDER, "output"),
        config=PATH_TO_CONFIG,
        reload=False,
        host="127.0.0.1",
        port=8001,
    )
    project_config: ProjectConfig = (
        ProjectConfigLoader.load_using_server_config(server_config)
    )
    return project_config


def test(project_config: ProjectConfig) -> None:
    client = TestClient(create_app(project_config=project_config))
    response = client.get("/diff?tab=foo")
    assert response.status_code == 400

    response = client.get("/diff")
    assert response.status_code == 200
