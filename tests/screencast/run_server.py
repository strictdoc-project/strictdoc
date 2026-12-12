from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

STRICTDOC_ROOT = os.path.abspath(os.path.join(__file__, "../../.."))
assert Path(STRICTDOC_ROOT).is_dir(), STRICTDOC_ROOT
sys.path.insert(0, STRICTDOC_ROOT)

import psutil  # noqa: E402

from tests.end2end.server import SDocTestServer  # noqa: E402
from tests.screencast.fixture import DEV_SERVER_PORT  # noqa: E402
from tests.screencast.manual_scenarios import (  # noqa: E402
    DEFAULT_SCENARIO,
    SCENARIOS,
)


def find_pids_on_port(port: int) -> list[int]:
    result = subprocess.run(
        ["lsof", "-ti", f"tcp:{port}"],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return []
    return [int(pid) for pid in result.stdout.split()]


def describe_process(pid: int) -> str:
    try:
        cmdline = " ".join(psutil.Process(pid).cmdline())
    except psutil.NoSuchProcess:
        return f"PID {pid} (no longer running)"
    return f"PID {pid}: {cmdline}"


def is_previous_demo_server(pid: int) -> bool:
    try:
        cmdline = " ".join(psutil.Process(pid).cmdline())
    except psutil.NoSuchProcess:
        return False
    # Matched by shape (any strictdoc server bound to this dev port), not by
    # project directory: --focus can point at a different project per run.
    return (
        "strictdoc.cli.main" in cmdline
        and "server" in cmdline
        and f"--port {DEV_SERVER_PORT}" in cmdline
    )


def collect_pid_tree(pid: int) -> list[int]:
    try:
        process = psutil.Process(pid)
    except psutil.NoSuchProcess:
        return [pid]
    return [pid] + [child.pid for child in process.children(recursive=True)]


def free_dev_port(port: int) -> None:
    """
    Stop a previous run of this demo server on the port.

    If `port` is occupied by a previous run of this same demo server
    (matched by the fixture path in its command line), stop it. If it's
    occupied by anything else, raise instead of touching it.
    """

    pids = find_pids_on_port(port)
    if not pids:
        return

    foreign_pids = [pid for pid in pids if not is_previous_demo_server(pid)]
    if foreign_pids:
        details = "\n".join(f"  {describe_process(pid)}" for pid in foreign_pids)

        pid_tree: list[int] = []
        for pid in foreign_pids:
            pid_tree.extend(collect_pid_tree(pid))

        kill_command = "kill " + " ".join(str(pid) for pid in pid_tree)
        force_kill_command = "kill -9 " + " ".join(str(pid) for pid in pid_tree)
        msg = (
            f"Port {port} is occupied by another process, not a previous "
            f"run of this demo server:\n{details}\n"
            "Stop it yourself if you want to reuse this port, e.g.:\n"
            f"  {kill_command}\n"
            "If it doesn't respond (e.g. it has an active reloader "
            "process), force it:\n"
            f"  {force_kill_command}"
        )
        raise OSError(msg)

    for pid in pids:
        print(  # noqa: T201
            f"🔁 Stopping a previous demo server on port {port} ({pid})."
        )
        try:
            psutil.Process(pid).terminate()
        except psutil.NoSuchProcess:
            continue

    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if not find_pids_on_port(port):
            return
        time.sleep(0.1)

    for pid in find_pids_on_port(port):
        try:
            psutil.Process(pid).kill()
        except psutil.NoSuchProcess:
            continue


def _display_width(text: str) -> int:
    """
    Return the terminal column width of `text`.

    Terminal column width of `text`: wide characters (most emoji, CJK)
    render as 2 columns despite `len()` counting them as 1, which throws
    off plain `.center()`/`.ljust()` for a fixed-width box.
    """
    return sum(
        2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
        for ch in text
    )


def _center(text: str, width: int) -> str:
    padding = max(width - _display_width(text), 0)
    left = padding // 2
    return " " * left + text + " " * (padding - left)


def _ljust(text: str, width: int) -> str:
    return text + " " * max(width - _display_width(text), 0)


def print_banner(*, scenario: str, mode_label: str, url: str) -> None:
    """
    Print a banner in the style of the StrictDoc server startup banner.

    Print a banner in the same ASCII-box style as StrictDoc's own server
    startup banner (strictdoc/server/app.py::print_welcome_message), so this
    reads as part of the same product rather than a one-off print.
    """
    width = 72
    border = "=" * width

    lines = [
        f" {_center('StrictDoc 🎥 Screencast Manual Server', width - 2)} ",
        "",
        f" Scenario: {scenario}",
        f" Mode:     {mode_label}",
        f" URL:      {url}",
        "",
        " Press Ctrl+C to stop.",
    ]

    banner = (
        f"+{border}+\n"
        + "\n".join(f"|{_ljust(line, width)}|" for line in lines)
        + f"\n+{border}+"
    )
    print(banner)  # noqa: T201


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--focus",
        default=DEFAULT_SCENARIO,
        choices=sorted(SCENARIOS),
        help=(
            "Which screencast scenario's project to serve "
            f"(default: {DEFAULT_SCENARIO})."
        ),
    )
    parser.add_argument(
        "--edit",
        action="store_true",
        default=False,
        help=(
            "Serve the scenario's real, persistent files (the shared "
            "fixture itself, or a generated project reused across "
            "restarts) instead of a disposable, freshly rebuilt copy. "
            "Changes made through the UI are real and stick around; "
            "opt in only when that's the point."
        ),
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    try:
        project_dir, config_path = SCENARIOS[args.focus](args.edit)

        free_dev_port(DEV_SERVER_PORT)

        with SDocTestServer(
            input_path=str(project_dir),
            config_path=str(config_path) if config_path is not None else None,
            port=DEV_SERVER_PORT,
        ) as server:
            mode_label = (
                "editable (changes persist!)" if args.edit else "read-only copy"
            )
            print_banner(
                scenario=args.focus,
                mode_label=mode_label,
                url=server.get_host_and_port(),
            )

            server.process.wait()

    except KeyboardInterrupt:
        print("\n🛑 Stopping StrictDoc demo server.")  # noqa: T201

    except OSError as error:
        print(error, file=sys.stderr)  # noqa: T201
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
