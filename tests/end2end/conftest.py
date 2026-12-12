"""
@relation(SDOC-SRS-46, scope=file)
"""

# ruff: noqa: ARG001
import os
import sys
from pathlib import Path
from typing import Any, Generator, List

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


# tryfirst: pytest-xdist reads the xdist_group markers in its own
# pytest_collection_modifyitems hook. This hook must add the markers before.
@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(
    session: pytest.Session,
    config: pytest.Config,
    items: List[pytest.Item],
) -> None:
    """
    Called after collection has been performed, may filter or re-order
    the items in-place.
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
    The actual wrapper that gets called before and after every test.
    https://stackoverflow.com/a/61526101/598057
    """

    outcome = yield

    result = outcome.get_result()

    if result.when == "call":
        if result.failed:
            test_counter.total_failed += 1
