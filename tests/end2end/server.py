"""
The implementation is loosely based on:

A non-blocking read on a subprocess.PIPE in Python,
https://stackoverflow.com/a/4896288/598057
TODO: Consider switching from subprocess to asyncio for starting a server...
https://stackoverflow.com/a/68564737/598057

@relation(SDOC-SRS-46, scope=file)
"""

import contextlib
import datetime
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack, closing
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from time import sleep
from types import TracebackType
from typing import IO, Dict, List, NoReturn, Optional, Tuple, Type

import psutil
from psutil import NoSuchProcess
from typing_extensions import Self

from strictdoc import environment
from strictdoc.helpers.file_system import get_portable_temp_dir
from tests.end2end.conftest import test_environment


class ReadTimeout(Exception):
    def __init__(self, seconds_passed: float) -> None:
        assert isinstance(seconds_passed, float)
        self.seconds_passed = round(seconds_passed, 2)


class ServerStderrReadThread(Thread):
    def __init__(
        self, server: "SDocTestServer", process_stderr: IO[bytes]
    ) -> None:
        super().__init__(daemon=True)
        self.server: SDocTestServer = server
        self.process_stderr = process_stderr

    def run(self) -> None:
        # Iteration through the process_stderr.readline is blocking.
        for line in iter(self.process_stderr.readline, b""):
            self.server.stderr_queue.put(line)


class TestStderrLogThread(Thread):
    """
    Write the server's stderr lines to the log file.

    The writing stops when the thread gets the STOP_MARKER.
    SDocTestServer.close() puts the marker into the queue after
    the last stderr line, so the thread writes all lines and then exits at
    once.
    """

    STOP_MARKER = None

    def __init__(self, server: "SDocTestServer") -> None:
        super().__init__()
        self.server: SDocTestServer = server
        self.stderr_queue = server.stderr_queue

    def run(self) -> None:
        stderr_log_file = self.server.log_file_err
        while True:
            line_bytes = self.stderr_queue.get()
            if line_bytes is TestStderrLogThread.STOP_MARKER:
                break
            stderr_log_file.write(line_bytes)
            stderr_log_file.flush()


class SDocTestServer:
    @staticmethod
    def create(input_path: str) -> "SDocTestServer":
        if Path(input_path).is_dir():
            shutil.rmtree(input_path)
        Path(input_path).mkdir()

        return SDocTestServer(
            input_path=input_path,
            output_path=None,
            expectations=None,
        )

    def __init__(
        self,
        *,
        input_path: str,
        output_path: Optional[str] = None,
        config_path: Optional[str] = None,
        port: Optional[int] = None,
        expectations: Optional[List] = None,
        cwd: Optional[str] = None,
    ) -> None:
        is_parallel_execution = test_environment.is_parallel_execution

        assert Path(input_path).is_dir()
        if config_path is not None:
            assert Path(config_path).exists(), config_path
        if cwd is not None:
            assert Path(cwd).is_dir(), cwd

        self.path_to_tdoc_folder = input_path
        self.output_path: Optional[str] = output_path
        self.config_path: Optional[str] = config_path
        self.server_port: int = (
            port
            if port is not None
            else SDocTestServer._get_test_server_port()
            if is_parallel_execution
            else 5112
        )
        if SDocTestServer.check_existing_connection(
            "127.0.0.1", self.server_port
        ):
            msg = (
                "SDocTestServer: Cannot start a server because there is another"
                f"server already running at the port: {self.server_port}."
            )
            raise OSError(msg)
        path_to_tmp_dir = get_portable_temp_dir()
        self.path_to_out_log = os.path.join(
            path_to_tmp_dir, f"strictdoc_server.{self.server_port}.out.log"
        )
        self.path_to_err_log = os.path.join(
            path_to_tmp_dir, f"strictdoc_server.{self.server_port}.err.log"
        )

        self.expectations = (
            expectations
            if expectations is not None
            else ["INFO:     Application startup complete."]
        )

        self.cwd: str = cwd if cwd is not None else input_path
        self.path_to_strictdoc: str = os.path.join(
            environment.path_to_strictdoc, "strictdoc/cli/main.py"
        )

        # All of these below become initialized/used starting from run()
        self.process = None
        self.log_file_out = None
        self.log_file_err = None
        self.stderr_queue = Queue()
        self.exit_stack = ExitStack()
        self.server_stderr_capture_thread: Optional[ServerStderrReadThread] = (
            None
        )
        self.test_stderr_log_thread: Optional[TestStderrLogThread] = None

    def __enter__(self) -> Self:
        try:
            self.run()
        except Exception as e:
            # If a ReadTimeout or any other error happens during startup,
            # __exit__ will not be executed. We need to trigger the cleanup manually.
            print(  # noqa: T201
                "\n[SDocTestServer] Exception during startup, cleaning up!"
            )
            self.close(exit_due_exception=e)
            raise
        else:
            return self

    def __exit__(
        self,
        type__: Optional[Type[BaseException]],
        reason_exception: Optional[BaseException],
        traceback: Optional[TracebackType],
    ) -> None:
        self.close(exit_due_exception=reason_exception)
        if reason_exception is not None:
            raise reason_exception from None

    def run(self) -> None:
        if self.output_path is None:
            self.output_path = self.exit_stack.enter_context(
                tempfile.TemporaryDirectory()
            )

        # The exit stack closes the log files. Ruff does not see this because
        # the exit stack is an attribute and not a with statement.
        self.log_file_out = self.exit_stack.enter_context(
            Path(self.path_to_out_log).open("wb")  # noqa: SIM115
        )
        self.log_file_err = self.exit_stack.enter_context(
            Path(self.path_to_err_log).open("wb")  # noqa: SIM115
        )

        strictdoc_args, strictdoc_env = self._get_strictdoc_command()

        process = subprocess.Popen(
            strictdoc_args,
            stdout=self.log_file_out.fileno(),
            stderr=subprocess.PIPE,
            shell=False,
            cwd=self.cwd,
            env=strictdoc_env,
        )
        self.process = process

        self.server_stderr_capture_thread = ServerStderrReadThread(
            server=self,
            process_stderr=process.stderr,
        )
        self.server_stderr_capture_thread.start()

        # Capture first startup lines.
        self.capture_expected_server_stderr_response(
            expectations=self.expectations,
        )

        # Continue writing captured stderr output to the log file.
        self.test_stderr_log_thread = TestStderrLogThread(server=self)
        self.test_stderr_log_thread.start()

        sleep(test_environment.warm_up_interval_seconds)
        print(  # noqa: T201
            f"SDocTestServer: "
            f"Server is up and running on port: {self.server_port}."
        )

    def close(self, *, exit_due_exception: Optional[BaseException]) -> None:
        self._stop_server_process()
        # The server may have exited on its own. The stderr log thread still
        # needs a stop marker. Otherwise, Python waits for the thread at exit.
        self._close_logs(exit_due_exception)

    def get_host_and_port(self) -> str:
        return f"http://localhost:{self.server_port}"

    def _stop_server_process(self) -> None:
        if self.process is not None:
            try:
                parent = psutil.Process(self.process.pid)
            except NoSuchProcess:
                print(  # noqa: T201
                    "SDocTestServer: "
                    "no need to stop the server process because it is not running: "
                    f"{self.process.pid}.",
                    flush=True,
                )
                return

            if not parent.is_running():
                return

            # On Windows, the server process can exit between the
            # is_running() check and the children() call.
            try:
                child_processes = parent.children(recursive=True)
            except NoSuchProcess:
                print(  # noqa: T201
                    "SDocTestServer: "
                    "no need to stop the server process because it is not running: "
                    f"{self.process.pid}.",
                    flush=True,
                )
                return
            child_processes_ids = list(map(lambda p: p.pid, child_processes))
            print(  # noqa: T201
                "SDocTestServer: "
                "stopping server and worker processes: "
                f"{parent.pid} -> {child_processes_ids}"
            )

            #
            # Sending SIGTERM to StrictDoc's FastAPI.
            # When running with code coverage, the FastAPI server subscribes to
            # SIGTERM in order to save the current code coverage when the
            # process is being terminated.
            #
            self.process.send_signal(signal.SIGTERM)
            # The server process may not exit within 1 second, e.g. when
            # running with code coverage which does extra work (flushing
            # coverage data) on SIGTERM. It is still given a chance to
            # exit gracefully below, together with the child processes.
            with contextlib.suppress(subprocess.TimeoutExpired):
                self.process.wait(timeout=1)
            self.process.terminate()

            for process_ in child_processes:
                try:
                    if process_.is_running():
                        process_.send_signal(signal.SIGTERM)
                except psutil.NoSuchProcess:
                    continue

            #
            # Wait for all processes (main server + children) to exit
            # gracefully.
            #
            all_processes = [parent, *child_processes]
            start_time = time.monotonic()
            timeout = 5
            while True:
                alive = [p for p in all_processes if p.is_running()]
                if len(alive) == 0:
                    print(  # noqa: T201
                        "SDocTestServer: "
                        "server and worker processes were terminated "
                        "successfully: "
                        f"{parent.pid} -> {child_processes_ids}"
                    )
                    break

                if (time.monotonic() - start_time) > timeout:
                    print(  # noqa: T201
                        "SDocTestServer: "
                        "Timeout reached. Some StrictDoc server processes "
                        "did not terminate: "
                        f"{alive}."
                    )
                    for process in all_processes:
                        try:
                            if process.is_running():
                                process.kill()
                        except psutil.NoSuchProcess:
                            continue
                    break

                time.sleep(0.1)

            start_time = datetime.datetime.now(datetime.timezone.utc)
            while True:
                if not SDocTestServer.check_existing_connection(
                    "127.0.0.1", self.server_port
                ):
                    break

                check_time = datetime.datetime.now(datetime.timezone.utc)
                diff_time = (check_time - start_time).total_seconds()
                if diff_time > float(test_environment.server_term_timeout):
                    msg = (
                        "SDocTestServer: Sent SIGTERM to a server but could not"
                        "wait until the server port is released: "
                        f"{self.server_port}."
                    )
                    raise OSError(msg)
                sleep(0.1)

    def _close_logs(self, exit_due_exception: Optional[BaseException]) -> None:
        # The read thread ends when the stopped server closes its stderr. After
        # that, the queue holds all stderr lines, and the stop marker goes
        # after the last line.
        if self.server_stderr_capture_thread is not None:
            self.server_stderr_capture_thread.join()

        if self.test_stderr_log_thread is not None:
            self.stderr_queue.put(TestStderrLogThread.STOP_MARKER)
            self.test_stderr_log_thread.join()

        self.exit_stack.close()

        if exit_due_exception is not None:
            print(  # noqa: T201
                "\nSDocTestServer: exiting due to an exception.\n"
            )
            print(f"--- Exception ---\n {exit_due_exception}")  # noqa: T201
            last_lines_number = 25
            print(  # noqa: T201
                f"\n--- Captured Uvicorn stdout "
                f"(last {last_lines_number} lines) ---\n"
            )
            with Path(self.path_to_out_log).open(
                encoding="utf8"
            ) as out_temp_file:
                out_temp_file_lines = out_temp_file.readlines()[
                    -last_lines_number:
                ]
                print("".join(out_temp_file_lines))  # noqa: T201
            print("\n--- Captured Uvicorn stderr ---\n")  # noqa: T201

            with Path(self.path_to_err_log).open(
                encoding="utf8"
            ) as err_temp_file:
                print(err_temp_file.read())  # noqa: T201

    def _get_strictdoc_command(self) -> Tuple[List[str], Dict[str, str]]:
        # It is important that the current environment is passed along with the
        # server command, otherwise the Python packages will not be discovered.
        strictdoc_env: Dict[str, str] = dict(os.environ)
        strictdoc_env["PYTHONPATH"] = str(Path.cwd())
        strictdoc_env["STRICTDOC_ENV"] = "test"

        should_collect_coverage = test_environment.coverage
        strictdoc_args: List[str] = [sys.executable]
        if should_collect_coverage:
            path_to_coverage_rc = os.path.join(
                environment.path_to_strictdoc, ".coveragerc.end2end"
            )
            path_to_coverage = os.path.join(
                environment.path_to_strictdoc,
                "build/coverage/end2end_strictdoc",
                ".coverage",
            )
            strictdoc_args.extend(
                [
                    "-m",
                    "coverage",
                    "run",
                    f"--rcfile={path_to_coverage_rc}",
                    f"--data-file={path_to_coverage}",
                ]
            )
            strictdoc_env.update(
                {
                    # This is not used by coverage itself but StrictDoc uses it as
                    # a condition to activate the exit hooks for preserving coverage.
                    # See strictdoc.helpers.coverage.register_code_coverage_hook.
                    "COVERAGE_PROCESS_START": path_to_coverage_rc,
                }
            )

        strictdoc_args.extend(
            [
                "-m",
                "strictdoc.cli.main",
                "server",
                "--no-reload",
                "--port",
                str(self.server_port),
                self.path_to_tdoc_folder,
            ]
        )

        if self.config_path:
            strictdoc_args.extend(["--config", self.config_path])
        if self.output_path is not None:
            strictdoc_args.extend(
                [
                    "--output-path",
                    self.output_path,
                ]
            )

        return strictdoc_args, strictdoc_env

    @staticmethod
    def _get_test_server_port() -> int:
        # Each pytest-xdist worker gets its own port, derived from the worker
        # name: gw0 -> 5200, gw1 -> 5201, and so on. The range starts above
        # the fixed ports that some tests pass explicitly (5112, 5123).
        base_server_test_port = 5200
        worker_name = os.environ.get("PYTEST_XDIST_WORKER", "gw0")
        match = re.fullmatch(r"gw(\d+)", worker_name)
        assert match is not None, worker_name
        return base_server_test_port + int(match.group(1))

    @staticmethod
    def check_existing_connection(host: str, port: int) -> bool:
        with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as sock:
            return sock.connect_ex((host, port)) == 0

    @staticmethod
    def _raise_read_timeout(
        seconds_passed: float, received_input: List[str]
    ) -> NoReturn:
        """
        Print the server output received so far and raise ReadTimeout.

        The output helps to see why the server did not respond as expected.
        """
        timeout_exception = ReadTimeout(seconds_passed)
        print(  # noqa: T201
            "\nFailed to get an expected response from the server within "
            f"{timeout_exception.seconds_passed} seconds."
        )
        received_lines = "".join(received_input)
        print(f"\n--- Received input ---\n\n{received_lines}")  # noqa: T201
        raise timeout_exception

    def capture_expected_server_stderr_response(
        self, expectations: List[str]
    ) -> None:
        received_input = []

        start_time = datetime.datetime.now(datetime.timezone.utc)

        while len(expectations) > 0:
            check_time = datetime.datetime.now(datetime.timezone.utc)
            diff_time = (check_time - start_time).total_seconds()
            if diff_time > float(test_environment.wait_timeout_seconds):
                self._raise_read_timeout(diff_time, received_input)

            try:
                line_bytes = self.stderr_queue.get(
                    timeout=test_environment.poll_timeout_seconds
                )
                assert isinstance(line_bytes, bytes), line_bytes
                self.log_file_err.write(line_bytes)

                if len(expectations) > 0:
                    line_string = line_bytes.decode("utf-8")
                    current_expectation = expectations[0]
                    received_input.append(line_string)
                    # The expectation must occur in the line. The
                    # reverse check accepted any empty line.
                    if current_expectation in line_string:
                        expectations.pop(0)
            except Empty:
                pass
