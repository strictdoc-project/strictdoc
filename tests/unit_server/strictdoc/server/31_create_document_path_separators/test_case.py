"""
@relation(SDOC-SRS-107, scope=file)
"""

from pathlib import Path
from typing import List

import pytest
from fastapi.testclient import TestClient

from strictdoc.cli.commands.server_config import ServerCLICommandConfig
from strictdoc.core.project_config import ProjectConfig
from strictdoc.server.app import create_app


def create_client(
    input_path: Path, output_path: Path, include_doc_paths: List[str]
) -> TestClient:
    input_path.mkdir()
    server_config = ServerCLICommandConfig(
        debug=False,
        command="server",
        input_path=str(input_path),
        output_path=str(output_path),
        config=None,
        reload=False,
        host="127.0.0.1",
        port=8001,
    )
    project_config: ProjectConfig = ProjectConfig.default_config()
    project_config.integrate_server_config(server_config)
    project_config.include_doc_paths = include_doc_paths
    project_config.exclude_doc_paths = ["_draft"]
    return TestClient(create_app(project_config=project_config))


@pytest.mark.parametrize(
    "document_path",
    ["docs/sub/new.sdoc", "docs\\sub\\new.sdoc", "\\docs/sub\\new.sdoc"],
)
def test_path_separators_are_equal(tmp_path: Path, document_path: str) -> None:
    input_path = tmp_path / "input"
    client = create_client(input_path, tmp_path / "output", ["/docs/"])

    response = client.post(
        "/actions/project_index/create_document",
        data={"document_title": "New", "document_path": document_path},
    )

    assert response.status_code == 200
    assert "is not a valid path" not in response.text
    assert [
        path_.relative_to(input_path).as_posix()
        for path_ in input_path.rglob("*.sdoc")
    ] == ["docs/sub/new.sdoc"]


@pytest.mark.parametrize(
    "document_path",
    ["docs\\_draft\\new.sdoc", "other\\new.sdoc", "docs\\..\\new.sdoc"],
)
def test_invalid_paths_are_rejected(tmp_path: Path, document_path: str) -> None:
    input_path = tmp_path / "input"
    client = create_client(input_path, tmp_path / "output", ["/docs/"])

    response = client.post(
        "/actions/project_index/create_document",
        data={"document_title": "New", "document_path": document_path},
    )

    assert response.status_code == 200
    assert "Document path" in response.text
    assert list(input_path.rglob("*.sdoc")) == []


def test_excluded_path_is_rejected_without_include_paths(
    tmp_path: Path,
) -> None:
    input_path = tmp_path / "input"
    client = create_client(input_path, tmp_path / "output", [])

    response = client.post(
        "/actions/project_index/create_document",
        data={
            "document_title": "New",
            "document_path": "docs\\_draft\\new.sdoc",
        },
    )

    assert response.status_code == 200
    assert "exclude_doc_paths" in response.text
    assert list(input_path.rglob("*.sdoc")) == []
