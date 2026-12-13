"""
@relation(SDOC-SRS-111, scope=file)
"""

import os
from pathlib import Path
from typing import Dict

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


def test_head_plus_as_left_revision_shows_an_error(
    project_config: ProjectConfig,
) -> None:
    # HEAD+ stands for the uncommitted changes, so it can only be the right
    # revision. The server rejects it as the left revision before it calls
    # Git, shows the error message on the page and answers with 422.
    client = TestClient(create_app(project_config=project_config))
    response = client.get(
        "/diff", params={"left_revision": "HEAD+", "right_revision": "HEAD"}
    )
    assert response.status_code == 422
    assert "Left revision argument" in response.text
    assert "is not supported" in response.text


@pytest.mark.parametrize("tab", ["diff", "changelog"])
@pytest.mark.parametrize(
    "params",
    [
        {"left_revision": "HEAD+", "right_revision": "HEAD"},
        {"left_revision": "HEAD"},
    ],
)
def test_diff_result_with_invalid_revisions_renders_an_empty_frame(
    project_config: ProjectConfig, tab: str, params: Dict[str, str]
) -> None:
    # The /diff page shows the error message. The result frame of the page
    # loads /diff_result, which must answer with an empty frame instead of
    # failing to render its template.
    client = TestClient(create_app(project_config=project_config))
    response = client.get("/diff_result", params={**params, "tab": tab})
    assert response.status_code == 422
    assert '<turbo-frame id="diff_result">' in response.text
