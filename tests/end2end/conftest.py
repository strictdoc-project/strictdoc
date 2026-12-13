"""
@relation(SDOC-SRS-46, scope=file)
"""

# ruff: noqa: ARG001
import os
import sys
from pathlib import Path
from typing import Any, Generator, List

import psutil
import pytest
from seleniumbase.config import settings

from strictdoc.helpers.shard import get_shard
from tests.end2end.sdoc_test_environment import SDocTestEnvironment

STRICTDOC_PATH = os.path.abspath(os.path.join(__file__, "../../.."))
assert Path(STRICTDOC_PATH).exists(), f"does not exist: {STRICTDOC_PATH}"
sys.path.append(STRICTDOC_PATH)

DOWNLOADED_FILES_PATH = os.path.join(STRICTDOC_PATH, "downloaded_files")

# All tests that use DOWNLOADED_FILES_PATH run in this xdist group. The tests
# delete the folder and download files with the same names, for example
# export.reqif. See pytest_collection_modifyitems().
DOWNLOADED_FILES_XDIST_GROUP = pytest.mark.xdist_group(name="downloaded_files")

test_environment: SDocTestEnvironment = SDocTestEnvironment.create_default()

# The main pytest process stores its PID in this environment variable. Every
# process that the tests start inherits the variable: the pytest-xdist workers,
# the StrictDoc servers, ChromeDriver, and Chrome.
# pytest_unconfigure() uses the variable to find the processes that are still
# running after the tests.
SESSION_PID_ENV_VARIABLE = "STRICTDOC_END2END_PYTEST_PID"


# tryfirst=True: pytest-xdist reads the xdist_group markers in its own
# pytest_collection_modifyitems hook. This hook must add the markers before.
@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(
    session: pytest.Session,
    config: pytest.Config,
    items: List[pytest.Item],
) -> None:
    """
    Filter or re-order the items in-place after the collection.
    """

    # With --dist loadgroup, pytest-xdist runs all tests of one xdist group
    # on one worker, one after another. A test without an explicit group gets
    # the group of its file, because the tests of one file share the
    # .sandbox folder next to the file. The tests that download files share
    # the downloaded_files folder and have the explicit group
    # DOWNLOADED_FILES_XDIST_GROUP.
    for item in items:
        if item.get_closest_marker("xdist_group") is None:
            item.add_marker(
                pytest.mark.xdist_group(name=item.nodeid.split("::")[0])
            )

    shard = config.getoption("--strictdoc-shard")
    if shard is None:
        return

    shard_number, shard_total = map(int, shard.split("/"))
    shard_size = len(items) // shard_total

    left, right = get_shard(len(items), shard_total, shard_number)

    shard_items = items[left:right]
    items[:] = shard_items
    print(  # noqa: T201
        f"pytest: strictdoc: Shard argument provided: {shard}. "
        f"Shard size: {shard_size}. "
        f"Running tests in the range of: [{left}, {right})."
    )


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--strictdoc-long-timeouts", action="store_true", default=False
    )
    parser.addoption(
        "--strictdoc-parallelize", action="store_true", default=False
    )
    parser.addoption("--strictdoc-coverage", action="store_true", default=False)
    parser.addoption("--strictdoc-shard", type=str, default=None)


def pytest_configure(config: pytest.Config) -> None:
    long_timeouts = config.getoption("--strictdoc-long-timeouts")
    parallelize = config.getoption("--strictdoc-parallelize")
    coverage = config.getoption("--strictdoc-coverage")

    if long_timeouts:
        # Selenium timeout settings.
        settings.MINI_TIMEOUT = 5
        settings.SMALL_TIMEOUT = 20
        settings.LARGE_TIMEOUT = 30
        settings.EXTREME_TIMEOUT = 30

        test_environment.switch_to_long_timeouts()
    else:
        # Selenium timeout settings.
        settings.MINI_TIMEOUT = 2
        settings.SMALL_TIMEOUT = 7
        settings.LARGE_TIMEOUT = 10
        settings.EXTREME_TIMEOUT = 30

    if parallelize:
        test_environment.is_parallel_execution = True

    if coverage:
        test_environment.coverage = True

    # The pytest-xdist workers inherit the variable from the main process
    # and keep its value.
    os.environ.setdefault(SESSION_PID_ENV_VARIABLE, str(os.getpid()))


# trylast=True: SeleniumBase closes its browser session in its own
# pytest_unconfigure hook. This hook must run after it.
@pytest.hookimpl(trylast=True)
def pytest_unconfigure(config: pytest.Config) -> None:
    """
    Stop the processes that the tests left running.

    A process that outlives pytest can keep a copy of the pytest output pipe.
    The command that runs pytest, for example "invoke test-end2end", then
    waits for the end of the output and never exits. On Windows CI, this
    happened after all tests had passed, see #3400.
    """

    session_pid = str(os.getpid())
    # A pytest-xdist worker has no own session: the main process cleans up
    # after all workers have exited.
    if os.environ.get(SESSION_PID_ENV_VARIABLE) != session_pid:
        return

    leftover_processes = []
    # Read only the environment of each process: the filter needs nothing
    # else. ad_value=None: a process that denies access is skipped.
    for process in psutil.process_iter(["environ"], ad_value=None):
        if process.pid == os.getpid():
            continue
        process_environ = process.info["environ"]
        if (
            process_environ is not None
            and process_environ.get(SESSION_PID_ENV_VARIABLE) == session_pid
        ):
            leftover_processes.append(process)

    for process in leftover_processes:
        try:
            # The details are needed only for the log line.
            process_details = process.as_dict(
                ["ppid", "name", "cmdline"], ad_value=None
            )
            print(  # noqa: T201
                "pytest: strictdoc: stopping a process that the tests left "
                f"running: pid={process.pid}, "
                f"ppid={process_details['ppid']}, "
                f"name={process_details['name']}, "
                f"cmdline={process_details['cmdline']}.",
                flush=True,
            )
            process.kill()
        except psutil.NoSuchProcess:
            # The process has exited after the search.
            continue

    _, alive_processes = psutil.wait_procs(leftover_processes, timeout=5)
    for process in alive_processes:
        print(  # noqa: T201
            "pytest: strictdoc: a process that the tests left running did "
            f"not stop: pid={process.pid}.",
            flush=True,
        )


class GlobalTestCounter:
    def __init__(self) -> None:
        self.total: int = 0
        self.total_run: int = 0
        self.total_failed: int = 0


test_counter = GlobalTestCounter()


# How to get the count of tests collected?
# https://stackoverflow.com/a/66515819/598057
def pytest_runtestloop(session: pytest.Session) -> None:
    test_counter.total = len(session.items)


@pytest.fixture(autouse=True)
def run_around_tests() -> None:
    test_counter.total_run += 1

    print_line = (
        f"-> Starting Test {test_counter.total_run}/{test_counter.total}"
    )
    if test_counter.total_failed > 0:
        print_line += f" ({test_counter.total_failed} failed)"

    print(print_line)  # noqa: T201


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(
    item: pytest.Item, call: pytest.CallInfo[None]
) -> Generator[None, Any, None]:  # pylint: disable=unused-argument
    """
    Wrap every test: pytest calls this hook before and after the test.

    https://stackoverflow.com/a/61526101/598057
    """

    outcome = yield

    result = outcome.get_result()

    if result.when == "call" and result.failed:
        test_counter.total_failed += 1
