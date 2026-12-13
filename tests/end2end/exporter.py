"""
@relation(SDOC-SRS-46, scope=file)
"""

import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path
from time import sleep
from types import TracebackType
from typing import Optional, Type

from typing_extensions import Self

from strictdoc.helpers.file_system import get_portable_temp_dir
from tests.end2end.conftest import test_environment


class SDocTestHTMLExporter:
    def __init__(
        self,
        *,
        input_path: str,
        output_path: Optional[str] = None,
        config_path: Optional[str] = None,
    ) -> None:
        assert Path(input_path).is_dir()
        if config_path is not None:
            assert Path(config_path).exists()
        if output_path is not None:
            assert Path(output_path).exists()
            self.cleanup_output_path = False
        else:
            output_path = tempfile.mkdtemp()
            self.cleanup_output_path = True

        self.path_to_tdoc_folder = input_path
        self.output_path: str = output_path
        self.config_path: Optional[str] = config_path

        # The process ID keeps the log files of parallel test workers apart.
        path_to_tmp_dir = get_portable_temp_dir()
        self.path_to_out_log = os.path.join(
            path_to_tmp_dir, f"strictdoc_export.{os.getpid()}.out.log"
        )
        self.path_to_err_log = os.path.join(
            path_to_tmp_dir, f"strictdoc_export.{os.getpid()}.err.log"
        )
        self.exit_stack = ExitStack()

    def __enter__(self) -> Self:
        self.run()
        return self

    def __exit__(
        self,
        type__: Optional[Type[BaseException]],
        reason_exception: Optional[BaseException],
        traceback: Optional[TracebackType],
    ) -> None:
        self.close()

    def run(self) -> None:
        # sys.executable, not a bare "python": a nested subprocess spawn
        # like this one has been observed to resolve "python" via PATH to
        # the system interpreter rather than the current venv's on Windows,
        # even though the pytest process itself started under the venv.
        args = [
            sys.executable,
            "-m",
            "strictdoc.cli.main",
            "export",
        ]
        if self.config_path:
            args.extend(["--config", self.config_path])
        if self.output_path is not None:
            args.extend(
                [
                    "--output-dir",
                    self.output_path,
                ]
            )
        args.extend([self.path_to_tdoc_folder])

        # The exit stack closes the log files. Ruff does not see this because
        # the exit stack is an attribute and not a with statement.
        self.log_file_out = self.exit_stack.enter_context(
            Path(self.path_to_out_log).open("wb")  # noqa: SIM115
        )
        self.log_file_err = self.exit_stack.enter_context(
            Path(self.path_to_err_log).open("wb")  # noqa: SIM115
        )

        args_string = " ".join(args)
        print(  # noqa: T201
            f"SDocTestHTMLExporter: will execute command:\n{args_string}"
        )

        process = subprocess.run(  # pylint: disable=consider-using-with
            args,
            check=True,
            stdout=self.log_file_out.fileno(),
            stderr=self.log_file_err.fileno(),
            shell=False,
            capture_output=False,
        )
        self.process = process

        sleep(test_environment.warm_up_interval_seconds)
        print(  # noqa: T201
            f"SDocTestHTMLExporter: "
            f"Static HTML successfully exported to : {self.output_path}."
        )

    def get_output_path_as_uri(self) -> str:
        html_folder = Path(self.output_path) / "html"
        return html_folder.resolve().as_uri() + "/"

    def close(self) -> None:
        self.exit_stack.close()
        self.process = None

        if self.output_path is not None and self.cleanup_output_path:
            shutil.rmtree(self.output_path)
