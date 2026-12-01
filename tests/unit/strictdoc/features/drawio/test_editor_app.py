"""
@relation(SDOC-LLR-233, scope=file)
"""

import hashlib
import os
import time
import zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from typing import Any

import pytest

from strictdoc.core.project_config import ProjectConfig
from strictdoc.features.drawio import editor_app
from strictdoc.features.drawio.editor_app import prepare_drawio_editor_folder


def _project_config(tmp_path: Path, drawio_path: str) -> ProjectConfig:
    project_config = ProjectConfig(
        drawio_path=drawio_path,
        dir_for_sdoc_cache=str(tmp_path / "cache"),
    )
    project_config.input_paths = [str(tmp_path)]
    project_config.validate_and_finalize()
    return project_config


def _write_war(path: Path, index_html: str) -> None:
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("index.html", index_html)
        archive.writestr("js/app.min.js", "app")
        archive.writestr("WEB-INF/web.xml", "server")
        archive.writestr("META-INF/MANIFEST.MF", "server")


def test_01_no_local_editor() -> None:
    project_config = ProjectConfig()
    assert prepare_drawio_editor_folder(project_config) is None


def test_02_folder_is_served_as_it_is(tmp_path: Path) -> None:
    (tmp_path / "drawio").mkdir()
    (tmp_path / "drawio" / "index.html").write_text("editor")
    project_config = _project_config(tmp_path, "drawio")
    assert prepare_drawio_editor_folder(project_config) == str(
        tmp_path / "drawio"
    )


def test_03_archive_is_unpacked_once_without_server_parts(
    tmp_path: Path,
) -> None:
    _write_war(tmp_path / "draw.war", "editor v1")
    project_config = _project_config(tmp_path, "draw.war")

    folder = prepare_drawio_editor_folder(project_config)
    assert folder is not None
    assert (Path(folder) / "index.html").read_text() == "editor v1"
    assert (Path(folder) / "js" / "app.min.js").is_file()
    assert not (Path(folder) / "WEB-INF").exists()
    assert not (Path(folder) / "META-INF").exists()

    # The second start uses the unpacked folder.
    (Path(folder) / "index.html").write_text("unpacked before")
    assert prepare_drawio_editor_folder(project_config) == folder
    assert (Path(folder) / "index.html").read_text() == "unpacked before"

    # A new draw.war is unpacked again, and the old copy goes away.
    time.sleep(0.01)
    _write_war(tmp_path / "draw.war", "editor v2 with a new size")
    new_folder = prepare_drawio_editor_folder(project_config)
    assert new_folder is not None
    assert new_folder != folder
    assert (Path(new_folder) / "index.html").read_text() == (
        "editor v2 with a new size"
    )
    assert not os.path.exists(folder)


class _DrawWarServer:
    """
    Serves draw.war on a free local port and counts the requests.
    """

    def __init__(self, folder: Path) -> None:
        self.requests = 0
        server = self

        class Handler(SimpleHTTPRequestHandler):
            def __init__(self, *args: Any, **kwargs: Any) -> None:
                super().__init__(*args, directory=str(folder), **kwargs)

            def do_GET(self) -> None:
                server.requests += 1
                super().do_GET()

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002, ARG002
                pass

        self.http_server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        Thread(target=self.http_server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.http_server.server_port}/draw.war"

    def close(self) -> None:
        self.http_server.shutdown()
        self.http_server.server_close()


def test_04_local_editor_is_downloaded_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "release").mkdir()
    _write_war(tmp_path / "release" / "draw.war", "downloaded editor")
    checksum = hashlib.sha256(
        (tmp_path / "release" / "draw.war").read_bytes()
    ).hexdigest()
    server = _DrawWarServer(tmp_path / "release")
    try:
        monkeypatch.setattr(editor_app, "DRAWIO_WAR_URL", server.url)
        monkeypatch.setattr(editor_app, "DRAWIO_WAR_SHA256", checksum)
        project_config = ProjectConfig(
            drawio_editor="local",
            dir_for_sdoc_cache=str(tmp_path / "cache"),
        )

        folder = prepare_drawio_editor_folder(project_config)
        assert folder is not None
        assert (Path(folder) / "index.html").read_text() == (
            "downloaded editor"
        )
        assert not (Path(folder) / "WEB-INF").exists()

        # The next start uses the downloaded file and the unpacked folder.
        assert prepare_drawio_editor_folder(project_config) == folder
        assert server.requests == 1
    finally:
        server.close()


def test_05_failed_download_leaves_no_editor(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (tmp_path / "release").mkdir()
    _write_war(tmp_path / "release" / "draw.war", "changed editor")
    server = _DrawWarServer(tmp_path / "release")
    project_config = ProjectConfig(
        drawio_editor="local",
        dir_for_sdoc_cache=str(tmp_path / "cache"),
    )
    try:
        # A file with another checksum than the release is not used.
        monkeypatch.setattr(editor_app, "DRAWIO_WAR_URL", server.url)
        monkeypatch.setattr(editor_app, "DRAWIO_WAR_SHA256", "0" * 64)
        assert prepare_drawio_editor_folder(project_config) is None
        assert "another checksum" in capsys.readouterr().out

        # A server that does not answer.
        monkeypatch.setattr(
            editor_app, "DRAWIO_WAR_URL", "http://127.0.0.1:1/draw.war"
        )
        assert prepare_drawio_editor_folder(project_config) is None
        assert "drawio_path" in capsys.readouterr().out
    finally:
        server.close()
    assert list((tmp_path / "cache").rglob("*.war*")) == []
