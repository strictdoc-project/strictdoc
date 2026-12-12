import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from types import TracebackType
from typing import Any, Optional, Type

from typing_extensions import Self

PATH_TO_FAKE_DRAWIO = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "fake_drawio"
)


def write_drawio_strictdoc_config(
    path_to_project: str, option_name: str, option_value: str
) -> str:
    """
    Write a strictdoc_config.py with the DRAWIO feature.

    The file has the default features, the DRAWIO feature, and the option
    that names the editor, drawio_url or drawio_path. Return the path of the
    file.

    The value is written with repr(), which escapes the backslashes of a
    Windows path. Without it, Python reads them as escape sequences when it
    loads the config.
    """
    path_to_config = os.path.join(path_to_project, "strictdoc_config.py")
    with Path(path_to_config).open("w", encoding="utf8") as config_file:
        config_file.write(
            "from strictdoc.core.project_config import (\n"
            "    ProjectConfig,\n"
            "    ProjectConfigDefault,\n"
            ")\n"
            "\n"
            "\n"
            "def create_config() -> ProjectConfig:\n"
            "    return ProjectConfig(\n"
            "        project_features=[\n"
            "            *ProjectConfigDefault.DEFAULT_FEATURES,\n"
            '            "DRAWIO",\n'
            "        ],\n"
            f"        {option_name}={option_value!r},\n"
            "    )\n"
        )
    return path_to_config


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        pass


class FakeDrawioServer:
    """
    Serve a test double of the draw.io editor on a free port of its own.

    The test double is fake_drawio/index.html. The editor has another origin
    than the StrictDoc server, the same as the real draw.io editor.
    """

    def __init__(self) -> None:
        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            partial(_QuietHandler, directory=PATH_TO_FAKE_DRAWIO),
        )
        self.thread = Thread(target=self.server.serve_forever, daemon=True)

    def get_url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_port}/index.html"

    def write_strictdoc_config(self, path_to_project: str) -> str:
        """
        Write a strictdoc_config.py with the address of this editor.

        See write_drawio_strictdoc_config().
        """
        return write_drawio_strictdoc_config(
            path_to_project, "drawio_url", self.get_url()
        )

    def __enter__(self) -> Self:
        self.thread.start()
        return self

    def __exit__(
        self,
        exception_type: Optional[Type[BaseException]],
        exception: Optional[BaseException],
        traceback: Optional[TracebackType],
    ) -> None:
        self.server.shutdown()
        self.server.server_close()
