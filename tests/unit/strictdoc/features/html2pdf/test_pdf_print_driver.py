import os
import sys
from pathlib import Path
from subprocess import CalledProcessError
from typing import List, Tuple

import pytest
from html2pdf4doc.main import HPDExitCode

from strictdoc.core.project_config import ProjectConfig
from strictdoc.features.html2pdf import pdf_print_driver
from strictdoc.features.html2pdf.pdf_print_driver import (
    STDERR_TAIL_MAX_LINES,
    PDFPrintDriver,
    PDFPrintDriverException,
)

DOWNLOAD_FAILED_STDERR = """\
Traceback (most recent call last):
  File "html2pdf4doc/main.py", line 1, in get_chrome_driver
requests.exceptions.ConnectionError: HTTPSConnectionPool(host='example.com')
RuntimeError: GET request failed: https://example.com/LATEST_RELEASE
"""


@pytest.fixture(name="home")
def fixture_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> str:
    home = str(tmp_path / "home")
    # os.path.expanduser() reads HOME on POSIX and USERPROFILE on Windows.
    monkeypatch.setenv("HOME", home)
    monkeypatch.setenv("USERPROFILE", home)
    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.delenv("STRICTDOC_CACHE_DIR", raising=False)
    return home


def get_html2pdf4doc_cache_dir(
    monkeypatch: pytest.MonkeyPatch, project_config: ProjectConfig
) -> str:
    commands: List[List[str]] = []

    def run_html2pdf4doc(cmd: List[str]) -> Tuple[int, str]:
        commands.append(cmd)
        return 0, ""

    monkeypatch.setattr(PDFPrintDriver, "run_html2pdf4doc", run_html2pdf4doc)
    monkeypatch.setattr(
        pdf_print_driver.PDFPostprocessor,
        "rewrite_cross_document_links",
        lambda **_: None,
    )
    PDFPrintDriver.get_pdf_from_html(
        project_config, [("input.html", "input.pdf")], "."
    )
    assert len(commands) == 1
    cmd = commands[0]
    return cmd[cmd.index("--cache-dir") + 1]


@pytest.mark.usefixtures("home")
def test_10_default_config_uses_the_user_cache_dir(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project_config = ProjectConfig.default_config()
    assert project_config.is_default_dir_for_sdoc_cache

    assert get_html2pdf4doc_cache_dir(
        monkeypatch, project_config
    ) == os.path.join(
        project_config.environment.get_path_to_user_cache_dir(), "html2pdf"
    )


@pytest.mark.usefixtures("home")
def test_11_configured_cache_dir_is_used(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    project_config = ProjectConfig(dir_for_sdoc_cache=str(tmp_path / "cache"))
    assert not project_config.is_default_dir_for_sdoc_cache

    assert get_html2pdf4doc_cache_dir(
        monkeypatch, project_config
    ) == os.path.join(project_config.get_path_to_cache_dir(), "html2pdf")


@pytest.mark.usefixtures("home")
def test_12_cache_dir_from_environment_is_used(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("STRICTDOC_CACHE_DIR", "Output/_cache")
    project_config = ProjectConfig.default_config()
    assert not project_config.is_default_dir_for_sdoc_cache


def test_20_message_when_chrome_is_not_found() -> None:
    exception = PDFPrintDriverException(
        CalledProcessError(
            HPDExitCode.COULD_NOT_FIND_CHROME,
            ["html2pdf4doc"],
            stderr="error: could not find Chrome",
        )
    )
    assert (
        exception.get_server_user_message()
        == PDFPrintDriverException.CHROME_NOT_FOUND_MESSAGE
    )
    assert str(exception) == PDFPrintDriverException.CHROME_NOT_FOUND_MESSAGE


def test_21_message_when_chromedriver_download_fails() -> None:
    exception = PDFPrintDriverException(
        CalledProcessError(1, ["html2pdf4doc"], stderr=DOWNLOAD_FAILED_STDERR)
    )
    assert (
        exception.get_server_user_message()
        == PDFPrintDriverException.CHROMEDRIVER_DOWNLOAD_FAILED_MESSAGE
    )


def test_22_message_shows_the_last_stderr_line() -> None:
    exception = PDFPrintDriverException(
        CalledProcessError(
            1,
            ["html2pdf4doc"],
            stderr=(
                "Traceback (most recent call last):\n"
                "ValueError: something else\n"
                "[PYI-123:ERROR] Failed to execute script 'main'\n"
            ),
        )
    )
    assert (
        exception.get_server_user_message()
        == "HTML2PDF internal error: ValueError: something else"
    )


@pytest.mark.usefixtures("home")
def test_23_failed_print_raises_with_the_message(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        PDFPrintDriver,
        "run_html2pdf4doc",
        lambda _: (1, DOWNLOAD_FAILED_STDERR),
    )
    with pytest.raises(PDFPrintDriverException) as exception_info:
        PDFPrintDriver.get_pdf_from_html(
            ProjectConfig.default_config(), [("input.html", "input.pdf")], "."
        )
    assert (
        str(exception_info.value)
        == PDFPrintDriverException.CHROMEDRIVER_DOWNLOAD_FAILED_MESSAGE
    )


def test_30_stderr_is_passed_through_and_its_tail_is_kept(
    capfd: pytest.CaptureFixture[str],
) -> None:
    # The child process writes \r\n line endings as bytes, as a Python
    # process does on Windows, so that the test is the same on all platforms.
    script = (
        "import sys\n"
        "for i in range(150):\n"
        "    sys.stderr.buffer.write(f'line {i}\\r\\n'.encode())\n"
        "sys.stderr.buffer.write(b'last line without a newline')\n"
        "sys.exit(3)\n"
    )
    returncode, stderr_tail = PDFPrintDriver.run_html2pdf4doc(
        [sys.executable, "-c", script]
    )

    assert returncode == 3
    tail_lines = stderr_tail.splitlines()
    assert len(tail_lines) == STDERR_TAIL_MAX_LINES
    assert tail_lines[-2] == "line 149"
    assert tail_lines[-1] == "last line without a newline"
    assert "\r" not in stderr_tail

    # sys.stderr writes the line separator of the platform.
    captured_stderr = capfd.readouterr().err.replace(os.linesep, "\n")
    assert "line 0\n" in captured_stderr
    assert captured_stderr.endswith("line 149\nlast line without a newline")
