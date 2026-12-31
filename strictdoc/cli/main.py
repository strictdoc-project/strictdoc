# Needed to ensure that multiprocessing.freeze_support() is called
# in a frozen application (see main() below).
import multiprocessing
import os
import sys
from typing import Any, Dict, Optional

from strictdoc import environment
from strictdoc.cli.cli_arg_parser import (
    SDocArgsParser,
)
from strictdoc.cli.commands.about_command import AboutCLICommand
from strictdoc.cli.commands.apply_changes_command import ApplyChangesCLICommand
from strictdoc.cli.commands.convert import ConvertCLICommand
from strictdoc.cli.commands.export import ExportCLICommand
from strictdoc.cli.commands.format_command import FormatCLICommand
from strictdoc.cli.commands.launcher_command import (
    LauncherCLICommand,
    is_launcher_available,
)
from strictdoc.cli.commands.manage_assets_command import ManageAssetsCLICommand
from strictdoc.cli.commands.manage_autouid_command import (
    ManageAutoUIDCLICommand,
)
from strictdoc.cli.commands.manage_new_command import ManageNewCLICommand
from strictdoc.cli.commands.new_command import NewCLICommand
from strictdoc.cli.commands.server import ServerCLICommand
from strictdoc.cli.commands.version_command import VersionCLICommand
from strictdoc.helpers.coverage import register_code_coverage_hook
from strictdoc.helpers.exception import (
    ExceptionInfo,
    StrictDocChildProcessException,
)
from strictdoc.helpers.frozen import run_frozen_helper_command_if_requested
from strictdoc.helpers.parallelizer import Parallelizer
from strictdoc.helpers.timing import SimpleNominalExit, measure_performance


def create_command_registry() -> Dict[str, Any]:
    command_registry: Dict[str, Any] = {
        "about": AboutCLICommand,
        "apply-changes": ApplyChangesCLICommand,
        "convert": ConvertCLICommand,
        "export": ExportCLICommand,
        "format": FormatCLICommand,
        "manage": {
            "assets": ManageAssetsCLICommand,
            "auto-uid": ManageAutoUIDCLICommand,
            "new": ManageNewCLICommand,
        },
        "new": NewCLICommand,
        "server": ServerCLICommand,
        "version": VersionCLICommand,
    }

    if is_launcher_available():
        command_registry["launcher"] = LauncherCLICommand

    return command_registry


COMMAND_REGISTRY: Dict[str, Any] = create_command_registry()


def _main() -> None:
    # A frozen binary must call multiprocessing.freeze_support() before
    # parsing arguments: on Windows, "spawn" worker processes re-run this
    # executable with multiprocessing's own arguments, which StrictDoc's
    # parser would reject.
    # https://github.com/pyinstaller/pyinstaller/issues/7438
    if getattr(sys, "frozen", False):  # pragma: no cover
        multiprocessing.freeze_support()
        run_frozen_helper_command_if_requested()

    # The parser can raise when no arguments or incorrect arguments are provided.
    try:
        parser = SDocArgsParser.create_sdoc_args_parser(COMMAND_REGISTRY)
    except Exception as exception_:  # noqa: BLE001
        print(f"error: {exception_!s}", flush=True)  # noqa: T201
        sys.exit(1)

    if parser.is_debug_mode():
        environment.is_debug_mode = True

    if parser.is_development_mode():
        environment.is_development_mode = True

    if os.environ.get("STRICTDOC_ENV") == "test":
        environment.is_test_env = True

    # This is crucial for a good performance on macOS. Linux uses 'fork' by default.
    # Changed in version 3.8: On macOS, the spawn start method is now the default.
    # The fork start method should be considered unsafe as it can lead to crashes
    # of the subprocess as macOS system libraries may start threads. See bpo-33725.
    # https://docs.python.org/3/library/multiprocessing.html#contexts-and-start-methods
    # 2024-12-26: StrictDoc has been working with 'fork' just fine, so keep doing it until
    #             anything serious appears against using it.
    if sys.platform != "win32":
        multiprocessing.set_start_method("fork", force=True)
    else:  # pragma: no cover
        pass  # pragma: no cover

    # How to make python 3 print() utf8
    # https://stackoverflow.com/a/3597849/598057
    # sys.stdout.reconfigure(encoding='utf-8') for Python 3.7
    # The file stays open as stdout, so it cannot use a with statement.
    sys.stdout = open(  # pylint: disable=bad-option-value,consider-using-with  # noqa: SIM115
        1, "w", encoding="utf-8", closefd=False
    )

    register_code_coverage_hook()

    enable_parallelization = "--no-parallelization" not in sys.argv
    parallelizer = Parallelizer.create(enable_parallelization)

    exception_info: Optional[ExceptionInfo] = None
    try:
        parser.run(parallelizer)
    except SimpleNominalExit:
        raise
    except StrictDocChildProcessException as exception_info_:
        exception_info = exception_info_.exception_info
    except Exception as exception_:  # noqa: BLE001
        exception_info = ExceptionInfo(exception_)
    finally:
        parallelizer.shutdown()

        if exception_info is not None:
            if parser.is_debug_mode():
                print(exception_info.get_stack_trace(), flush=True)  # noqa: T201
            print(exception_info.get_detailed_error_message(), flush=True)  # noqa: T201
            if not parser.is_debug_mode():
                print(  # noqa: T201
                    "Rerun with strictdoc --debug <...> to enable stack trace printing.",
                    flush=True,
                )
            sys.exit(1)


def main() -> None:
    with measure_performance("Total execution time"):
        _main()


if __name__ == "__main__":
    main()
else:  # pragma: no cover
    pass
