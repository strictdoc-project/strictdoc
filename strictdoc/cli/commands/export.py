import argparse
import os
import sys
from typing import List, Optional

from strictdoc.cli.base_command import BaseCLICommand, CLIValidationError
from strictdoc.cli.commands._shared import (
    _check_reqif_profile,
    _SilentArgumentParser,
    add_config_argument,
)
from strictdoc.cli.commands.export_config import ExportCLICommandConfig
from strictdoc.core.project_config import ProjectConfigLoader
from strictdoc.features.html_single.html_single_config import (
    HTML_SINGLE_HANDLE,
    HTMLSingleFontsMode,
    HTMLSingleLibraryMode,
)
from strictdoc.formats.reqif.sdoc_reqif_fields import ReqIFProfile
from strictdoc.helpers.garbage_collector import create_long_lived_objects
from strictdoc.helpers.parallelizer import Parallelizer

EXPORT_FORMATS = [
    "html",
    "html2pdf",
    HTML_SINGLE_HANDLE,
    "markdown",
    "rst",
    "json",
    "excel",
    "reqif-sdoc",
    "reqifz-sdoc",
    "sdoc",
    "doxygen",
    "spdx",
]


def _preparse_config_path() -> Optional[str]:
    """
    Best-effort pre-parse of sys.argv to discover the project config path
    before the real argparse parse happens.

    This is needed because --formats is validated by an argparse `type=`
    callback, which runs during parsing -- before ExportCLICommand.run() loads
    the project config -- while custom Format handles registered in that
    same config are only known once it is loaded. Mirroring
    ExportCLICommand's own argument shape (rather than manually scanning
    sys.argv token by token) ensures option values aren't misread as
    positional input paths.
    """
    try:
        export_index = next(
            i
            for i, token in enumerate(sys.argv[1:], start=1)
            if token == "export"
        )
    except StopIteration:
        return None

    pre_parser = _SilentArgumentParser(add_help=False)
    ExportCLICommand.add_arguments(pre_parser, validate_formats=False)
    try:
        pre_args, _ = pre_parser.parse_known_args(sys.argv[export_index + 1 :])
    except (SystemExit, argparse.ArgumentError):
        return None

    if pre_args.config is not None:
        return str(pre_args.config)
    if pre_args.input_paths:
        input_path = str(pre_args.input_paths[0])
        return (
            os.path.dirname(input_path)
            if os.path.isfile(input_path)
            else input_path
        )
    return None


def _get_allowed_format_handles() -> List[str]:
    # Preserve the exact built-in order (used verbatim in the CLI's error
    # message), then append any custom Format handles registered by the
    # project config, if one can be found and loaded at this point.
    allowed_handles = list(EXPORT_FORMATS)

    config_path = _preparse_config_path()
    if config_path is None:
        return allowed_handles

    try:
        project_config = ProjectConfigLoader.load_from_path_or_get_default(
            path_to_config=config_path
        )
    except Exception:
        # A broken config surfaces properly later, when
        # ExportCLICommand.run() loads it for real.
        return allowed_handles

    for format_ in project_config.formats:
        for handle_ in format_.handles():
            if handle_ not in allowed_handles:
                allowed_handles.append(handle_)
    return allowed_handles


def _split_formats(formats: str) -> List[str]:
    return formats.split(",")


def _check_formats(formats: str) -> List[str]:
    formats_array = _split_formats(formats)
    allowed_handles = _get_allowed_format_handles()
    for fmt in formats_array:
        if fmt in allowed_handles:
            continue
        export_formats = ", ".join(map(lambda f: f"'{f}'", allowed_handles))
        message = f"invalid choice: '{fmt}' (choose from {export_formats})"
        raise argparse.ArgumentTypeError(message)
    return formats_array


def _check_git_revisions(git_revisions: str) -> str:
    if ".." not in git_revisions:
        message = (
            "Invalid Git revision pair. "
            'The expected format is: "<Git revision>..<Git revision>". '
            'Example: "HEAD^..HEAD".'
        )
        raise argparse.ArgumentTypeError(message)
    return git_revisions


def _parse_fields(fields: str) -> List[str]:
    fields_array = fields.split(",")
    return fields_array


class ExportCLICommand(BaseCLICommand):
    HELP = "Export documents to HTML and other formats."
    DETAILED_HELP = HELP

    @classmethod
    def add_arguments(
        cls, parser: argparse.ArgumentParser, *, validate_formats: bool = True
    ) -> None:
        command_parser_export = parser
        command_parser_export.add_argument(
            "input_paths",
            type=str,
            nargs="+",
            help="One or more folders with *.sdoc files",
        )
        command_parser_export.add_argument(
            "--output-dir", type=str, help="Output folder"
        )
        command_parser_export.add_argument(
            "--project-title", type=str, help="Project title"
        )
        command_parser_export.add_argument(
            "--formats",
            type=_check_formats if validate_formats else _split_formats,
            default=["html"],
            help="Export formats",
        )
        command_parser_export.add_argument(
            "--fields",
            type=_parse_fields,
            default=["uid", "statement", "parent"],
            help="Export fields, only used for Excel export",
        )
        command_parser_export.add_argument(
            "--generate-bundle-document",
            action="store_true",
            default=False,
            help=(
                "EXPERIMENTAL: "
                "In addition to generating individual documents, "
                "also create a concatenated bundle that contains "
                "all the documents together."
            ),
        )
        command_parser_export.add_argument(
            "--no-parallelization",
            action="store_true",
            help=(
                "Disables parallelization. "
                "All work happens in the main thread. "
                "This option may be useful for debugging."
            ),
        )
        command_parser_export.add_argument(
            "--enable-mathjax",
            action="store_true",
            help="Enables Mathjax support (only HTML export).",
        )
        command_parser_export.add_argument(
            "--included-documents",
            action="store_true",
            help=(
                "By default the included documents are not exported. "
                "This option makes both including and included documents to be exported."
            ),
        )
        command_parser_export.add_argument(
            "--reqif-profile",
            type=_check_reqif_profile,
            default=ReqIFProfile.P01_SDOC,
            help=(
                "ReqIF export profile "
                "(only for the reqif-sdoc and reqifz-sdoc formats)."
            ),
        )
        command_parser_export.add_argument(
            "--reqif-multiline-is-xhtml",
            default=False,
            action="store_true",
            help=(
                "Controls whether StrictDoc multiline fields are exported as XHTML "
                "when the option is provided. "
                "By default StrictDoc exports multiline fields with a STRING type."
            ),
        )
        command_parser_export.add_argument(
            "--reqif-enable-mid",
            default=False,
            action="store_true",
            help=(
                "Controls whether StrictDoc's MID field will be mapped to ReqIF "
                "SPEC-OBJECT's IDENTIFIER and vice versa when exporting/importing."
            ),
        )
        command_parser_export.add_argument(
            "--filter-nodes",
            dest="filter_nodes",
            type=str,
            help="Filter which nodes will be exported.",
        )
        command_parser_export.add_argument(
            "--view",
            type=str,
            help="Choose which view will be exported.",
        )
        command_parser_export.add_argument(
            "--generate-diff-git",
            type=_check_git_revisions,
            help=(
                "Generate Diff/Changelog for a given pair of Git revisions. "
                'Example: --generate-diff-git "HEAD^..HEAD"'
            ),
        )
        command_parser_export.add_argument(
            "--generate-diff-dirs",
            metavar=("OLD_PATH", "NEW_PATH"),
            nargs=2,
            help=(
                "Generate Diff/Changelog for a given pair of local directories. "
                'Example: --generate-diff-dirs "./old_path" "./new_path"'
            ),
        )
        command_parser_export.add_argument(
            "--chromedriver",
            type=str,
            help="Path to pre installed chromedriver for html2pdf. "
            "If not given, chromedriver is downloaded and saved to "
            "strictdoc cache.",
        )
        command_parser_export.add_argument(
            "--chrome-binary",
            type=str,
            help="Path to a Chrome/Chromium binary for html2pdf. "
            "If not given, html2pdf attempts to detect an existing "
            "Chrome installation.",
        )
        command_parser_export.add_argument(
            "--disable-ssl-check",
            action="store_true",
            default=False,
            help=(
                "Disable SSL certificate verification for HTML2PDF's "
                "HTTP downloads."
            ),
        )
        command_parser_export.add_argument(
            "--html-single-libraries",
            choices=HTMLSingleLibraryMode.ALL,
            default=None,
            help=(
                "Single-file HTML export: embed Mermaid, MathJax and "
                "PlantUML only if the content uses them (auto), always "
                "(embed), or load them from a CDN (cdn). "
                "Overrides the project config."
            ),
        )
        command_parser_export.add_argument(
            "--html-single-fonts",
            choices=HTMLSingleFontsMode.ALL,
            default=None,
            help=(
                "Single-file HTML export: embed StrictDoc's fonts (embed) "
                "or use the fonts of the reader's system (system). "
                "Overrides the project config."
            ),
        )
        command_parser_export.add_argument(
            "--html-single-include-source-files",
            action="store_true",
            default=False,
            help=(
                "Single-file HTML export: include the source file pages of "
                "the requirements-to-source traceability."
            ),
        )
        add_config_argument(command_parser_export)

    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.config: ExportCLICommandConfig = ExportCLICommandConfig(
            **vars(args)
        )

    def run(self, parallelizer: Parallelizer) -> None:
        export_config = self.config
        try:
            export_config.validate()
        except CLIValidationError as exception_:
            raise exception_
        project_config = ProjectConfigLoader.load_using_export_config(
            export_config
        )
        parallelization_value = (
            "Disabled" if export_config.no_parallelization else "Enabled"
        )
        print(  # noqa: T201
            f"Parallelization: {parallelization_value}", flush=True
        )
        # Imported here so that the other commands do not load the export
        # code.
        from strictdoc.features.export.export_action import (  # noqa: PLC0415
            ExportAction,
        )

        # The traceability index lives until the process exits.
        with create_long_lived_objects():
            export_action = ExportAction(
                project_config=project_config,
                parallelizer=parallelizer,
            )
        export_action.export()
