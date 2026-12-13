"""
@relation(SDOC-SRS-39, scope=file)
"""

import datetime
import mimetypes
import os
import re
import tempfile
import types
import zipfile
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    ClassVar,
    Dict,
    List,
    Optional,
    Tuple,
    Union,
)

import toml

from strictdoc import __version__, environment
from strictdoc.cli.commands.convert_config import ConvertCLICommandConfig
from strictdoc.cli.commands.export_config import ExportCLICommandConfig
from strictdoc.cli.commands.format_config import FormatCLICommandConfig
from strictdoc.cli.commands.manage_assets_config import (
    ManageAssetsCLICommandConfig,
)
from strictdoc.cli.commands.manage_autouid_config import (
    ManageAutoUIDCLICommandConfig,
)
from strictdoc.cli.commands.manage_new_config import ManageNewCLICommandConfig
from strictdoc.cli.commands.server_config import ServerCLICommandConfig
from strictdoc.core.environment import SDocRuntimeEnvironment
from strictdoc.core.feature import Feature
from strictdoc.core.plugin import StrictDocPlugin
from strictdoc.features.html_single.html_single_config import (
    HTML_SINGLE_DEFAULT_CDN_URL,
    HTML_SINGLE_HANDLE,
    HTMLSingleFontsMode,
    HTMLSingleLibraryMode,
    validate_html_single_config,
)
from strictdoc.formats.reqif.sdoc_reqif_fields import ReqIFProfile
from strictdoc.formats.sdoc.constants import SDocMarkup
from strictdoc.helpers.auto_described import auto_described
from strictdoc.helpers.deprecation_engine import DEPRECATION_ENGINE
from strictdoc.helpers.exception import StrictDocException
from strictdoc.helpers.file_modification_time import get_file_modification_time
from strictdoc.helpers.md5 import get_md5
from strictdoc.helpers.module import import_from_path
from strictdoc.helpers.net import is_valid_host, is_valid_url
from strictdoc.helpers.path_filter import validate_mask
from strictdoc.helpers.paths import is_path_in_directory

if TYPE_CHECKING:
    from strictdoc.core.format import Format
    from strictdoc.core.traceability_index import TraceabilityIndex
    from strictdoc.formats.sdoc.models.document import SDocDocument
    from strictdoc.formats.sdoc.models.grammar_element import GrammarElement
    from strictdoc.formats.sdoc.models.node import SDocNode

CustomNodePrefixFunction = Callable[
    [
        Union["SDocNode", "SDocDocument"],
        "GrammarElement",
        "SDocDocument",
        "TraceabilityIndex",
        "ProjectConfig",
    ],
    Optional[str],
]

CustomNodeUidFunction = Callable[
    [
        str,
        int,
        Union["SDocNode", "SDocDocument"],
        "GrammarElement",
        "SDocDocument",
        "TraceabilityIndex",
        "ProjectConfig",
    ],
    Optional[str],
]


def parse_relation_tuple(column_name: str) -> Optional[Tuple[str, str]]:
    match_result = re.search(
        r"^((Parent|Child|File)?)(\[(.{1,32})])?$", column_name
    )
    if match_result is None:
        return None
    return match_result.group(1), match_result.group(4)


@dataclass
class SourceNodesEntry:
    path: str
    uid: str
    node_type: str
    sdoc_to_source_map: Dict[str, str] = field(default_factory=dict)
    full_path: Optional[Path] = None


class ProjectFeature(str, Enum):
    # Stable features.
    TABLE_SCREEN = "TABLE_SCREEN"
    TRACEABILITY_SCREEN = "TRACEABILITY_SCREEN"
    DEEP_TRACEABILITY_SCREEN = "DEEP_TRACEABILITY_SCREEN"

    MATHJAX = "MATHJAX"

    # Experimental features.
    SEARCH = "SEARCH"
    HTML2PDF = "HTML2PDF"
    REQIF = "REQIF"
    DIFF = "DIFF"
    PROJECT_STATISTICS_SCREEN = "PROJECT_STATISTICS_SCREEN"
    TREE_MAP_SCREEN = "TREE_MAP_SCREEN"
    TRACEABILITY_MATRIX_SCREEN = "TRACEABILITY_MATRIX_SCREEN"
    REQUIREMENT_TO_SOURCE_TRACEABILITY = "REQUIREMENT_TO_SOURCE_TRACEABILITY"
    SOURCE_FILE_LANGUAGE_PARSERS = "SOURCE_FILE_LANGUAGE_PARSERS"

    MERMAID = "MERMAID"
    NESTOR = "NESTOR"
    DRAWIO = "DRAWIO"

    ALL_FEATURES = "ALL_FEATURES"

    @staticmethod
    def all() -> List[str]:
        return list(map(lambda c: c.value, ProjectFeature))


# Features that are now enabled by default and are no longer needed in the
# project configuration. ALL_FEATURES does not activate these features.
DEPRECATED_FEATURES: List[str] = [
    ProjectFeature.MATHJAX,
    ProjectFeature.MERMAID,
    ProjectFeature.SOURCE_FILE_LANGUAGE_PARSERS,
]


# The StrictDoc server serves a local draw.io editor (drawio_editor="local"
# or drawio_path) under this URL prefix.
DRAWIO_LOCAL_EDITOR_PREFIX = "/drawio"
DRAWIO_LOCAL_EDITOR_URL = f"{DRAWIO_LOCAL_EDITOR_PREFIX}/index.html"
DRAWIO_EDITORS = ("online", "local")


class ProjectConfigDefault:
    DEFAULT_PROJECT_TITLE = "Untitled Project"
    DEFAULT_DIR_FOR_SDOC_ASSETS = "_static"
    DEFAULT_DIR_FOR_OUTPUT = "output"
    DEFAULT_DIR_FOR_SDOC_CACHE = "output/_cache"

    DEFAULT_FEATURES: ClassVar[List[str]] = [
        ProjectFeature.TABLE_SCREEN,
        ProjectFeature.TRACEABILITY_SCREEN,
        ProjectFeature.DEEP_TRACEABILITY_SCREEN,
        ProjectFeature.SEARCH,
    ]
    DEFAULT_SERVER_HOST = "127.0.0.1"
    DEFAULT_SERVER_PORT = 5111
    DEFAULT_LAZY_DOCUMENT_LOADING_THRESHOLD = 200
    DEFAULT_BUNDLE_DOCUMENT_VERSION = "@GIT_VERSION (Git branch: @GIT_BRANCH)"
    DEFAULT_BUNDLE_DOCUMENT_COMMIT_DATE = "@GIT_COMMIT_DATETIME"
    DEFAULT_SECTION_BEHAVIOR = "[SECTION]"
    DEFAULT_DRAWIO_URL = "https://embed.diagrams.net"
    DEFAULT_DRAWIO_EDITOR = "online"


def resolve_favicon_variant(
    environment: SDocRuntimeEnvironment, is_running_on_server: bool
) -> str:
    """
    Resolve which favicon.svg.jinja variant identifies this process.
    """
    if environment.is_test_env:
        return "test"
    if environment.is_development_mode:
        return "dev"
    if not is_running_on_server:
        return "export"
    return "default"


@auto_described
class ProjectConfig:
    """
    @relation(SDOC-SRS-119, scope=class)
    """

    def __init__(
        self,
        *,
        project_title: str = ProjectConfigDefault.DEFAULT_PROJECT_TITLE,
        dir_for_sdoc_assets: str = ProjectConfigDefault.DEFAULT_DIR_FOR_SDOC_ASSETS,
        dir_for_sdoc_cache: str = ProjectConfigDefault.DEFAULT_DIR_FOR_SDOC_CACHE,
        project_features: Optional[List[Union[str, Feature]]] = None,
        server_host: str = ProjectConfigDefault.DEFAULT_SERVER_HOST,
        server_port: int = ProjectConfigDefault.DEFAULT_SERVER_PORT,
        lazy_document_loading_threshold: int = (
            ProjectConfigDefault.DEFAULT_LAZY_DOCUMENT_LOADING_THRESHOLD
        ),
        lazy_document_loading_compress_chunks: bool = True,
        input_paths: Optional[List[str]] = None,
        include_doc_paths: Optional[List[str]] = None,
        exclude_doc_paths: Optional[List[str]] = None,
        source_root_path: Optional[str] = None,
        include_source_paths: Optional[List[str]] = None,
        exclude_source_paths: Optional[List[str]] = None,
        grammars: Optional[Dict[str, str]] = None,
        test_report_root_dict: Optional[Dict[str, str]] = None,
        # Location of the main gcovr HTML report, that is, the -o file of
        # "gcovr --html-details": an http(s) URL or a file path.
        gcovr_html_report: Optional[str] = None,
        source_nodes: Optional[List[SourceNodesEntry]] = None,
        html2pdf_strict: bool = False,
        html2pdf_template: Optional[str] = None,
        html2pdf_forced_page_break_nodes: Optional[List[str]] = None,
        html2pdf_disable_ssl_check: bool = False,
        html_single_libraries: str = HTMLSingleLibraryMode.AUTO,
        html_single_library_modes: Optional[Dict[str, str]] = None,
        html_single_fonts: str = HTMLSingleFontsMode.EMBED,
        html_single_cdn_url: str = HTML_SINGLE_DEFAULT_CDN_URL,
        html_single_include_source_files: bool = False,
        bundle_document_uid: Optional[str] = None,
        bundle_document_version: Optional[
            str
        ] = ProjectConfigDefault.DEFAULT_BUNDLE_DOCUMENT_VERSION,
        bundle_document_date: Optional[
            str
        ] = ProjectConfigDefault.DEFAULT_BUNDLE_DOCUMENT_COMMIT_DATE,
        traceability_matrix_relation_columns: Optional[
            List[Tuple[str, Optional[str]]]
        ] = None,
        reqif_profile: str = ReqIFProfile.P01_SDOC,
        # FIXME: Change to true by default.
        reqif_multiline_is_xhtml: bool = False,
        # FIXME: Change to true by default.
        reqif_enable_mid: bool = False,
        reqif_import_markup: Optional[str] = None,
        diff_git_revisions: Optional[str] = None,
        diff_dir_revisions: Optional[Tuple[str, str]] = None,
        chromedriver: Optional[str] = None,
        chrome_binary: Optional[str] = None,
        # FIXME: The section_behavior field will be removed by the end of 2025-Q4.
        section_behavior: Optional[
            str
        ] = ProjectConfigDefault.DEFAULT_SECTION_BEHAVIOR,
        statistics_generator: Optional[str] = None,
        document_line_width: Optional[int] = None,
        # Logo path can be set in the project config to customize the launcher's appearance for a specific project.
        launcher_logo_path: Optional[str] = None,
        # Favicon path can be set in the project config to customize the
        # browser-tab favicon. Applies in every mode, including the
        # dev/test server, overriding the built-in favicon there too.
        favicon_path: Optional[str] = None,
        # Custom CSS path can be set in the project config to extend or
        # override StrictDoc's default stylesheets in the HTML export and
        # on the server.
        custom_css_path: Optional[str] = None,
        # The address of the draw.io editor that the diagram widget loads
        # in embed mode (the DRAWIO feature), for example a self-hosted
        # editor. Without it, the widget uses the public embed.diagrams.net.
        drawio_url: Optional[str] = None,
        # "online" (the default) or "local". A local editor is served by the
        # StrictDoc server. Without drawio_path, StrictDoc downloads the
        # draw.io version that it pins (see editor_app.py).
        drawio_editor: str = ProjectConfigDefault.DEFAULT_DRAWIO_EDITOR,
        # A local copy of the draw.io editor that the user brings: the
        # draw.war file of a draw.io release or the folder unpacked from it.
        # Makes the editor local. Cannot be used together with drawio_url.
        drawio_path: Optional[str] = None,
        user_plugin: Optional[StrictDocPlugin] = None,
        # Optional custom Python function for defining a node's UID prefix.
        custom_node_prefix_function: Optional[CustomNodePrefixFunction] = None,
        # Optional custom Python function for composing a node's full UID
        # from its resolved prefix and next available number.
        custom_node_uid_function: Optional[CustomNodeUidFunction] = None,
        formats: Optional[List["Format"]] = None,
        # Reserved for StrictDoc's internal use.
        _config_last_update: Optional[datetime.datetime] = None,
    ) -> None:
        self.environment: SDocRuntimeEnvironment = environment

        # Settings obtained from the strictdoc.toml config file.
        self.project_title: str = project_title
        self.dir_for_sdoc_assets: str = dir_for_sdoc_assets

        # Whether the cache folder is StrictDoc's default, i.e. neither the
        # project config nor STRICTDOC_CACHE_DIR chose one.
        self.is_default_dir_for_sdoc_cache: bool = (
            dir_for_sdoc_cache
            == ProjectConfigDefault.DEFAULT_DIR_FOR_SDOC_CACHE
            and not os.environ.get("STRICTDOC_CACHE_DIR")
        )

        if env_cache_dir := os.environ.get("STRICTDOC_CACHE_DIR"):
            # The only use case for STRICTDOC_CACHE_DIR is to make the cache
            # local to an itest folder.
            assert env_cache_dir == "Output/_cache", env_cache_dir
            dir_for_sdoc_cache = env_cache_dir
        elif dir_for_sdoc_cache == "$TMPDIR":
            dir_for_sdoc_cache = os.path.join(
                tempfile.gettempdir(),
                "strictdoc_cache",
                get_md5(str(Path.cwd())),
            )

        # Adding a __version__ part to the cache directory improves traceability
        # by indicating which StrictDoc version the cache belongs to.
        # This helps prevent issues when switching between versions that may use
        # incompatible cache schemas.
        dir_for_sdoc_cache = os.path.join(dir_for_sdoc_cache, __version__)

        self.dir_for_sdoc_cache: str = dir_for_sdoc_cache

        #
        # project_features
        #
        project_features_: List[Union[str, Feature]] = (
            project_features
            if project_features is not None
            else list(ProjectConfigDefault.DEFAULT_FEATURES)
        )
        self.project_features: List[Union[str, Feature]] = (
            ProjectConfig._normalize_project_features(project_features_)
        )

        #
        # server_host and server_port
        #
        assert is_valid_host(server_host), (
            f"config: server_host: invalid host: {server_host}."
        )
        self.server_host: str = server_host

        assert isinstance(server_port, int), (
            f"config: server_port: invalid port: {server_port}."
        )
        assert 1024 < server_port < 65000, (
            f"config: server_port: invalid port: {server_port}."
        )
        self.server_port: int = server_port

        #
        # lazy_document_loading_threshold
        # Applies only to the document screen. Documents with more content
        # nodes than this are rendered in lazily loaded chunks on the
        # server instead of all at once. A value of 0 disables the chunked
        # rendering of documents.
        #
        assert isinstance(lazy_document_loading_threshold, int), (
            "config: lazy_document_loading_threshold: must be a non-negative "
            f"integer: {lazy_document_loading_threshold}."
        )
        assert lazy_document_loading_threshold >= 0, (
            "config: lazy_document_loading_threshold: must be a non-negative "
            f"integer: {lazy_document_loading_threshold}."
        )
        self.lazy_document_loading_threshold: int = (
            lazy_document_loading_threshold
        )

        #
        # lazy_document_loading_compress_chunks
        # Applies only to the static HTML export. When True, StrictDoc
        # stores the content chunks of a chunked document gzip-compressed
        # and base64-encoded. When False, StrictDoc stores the chunks as
        # plain HTML strings.
        #
        assert isinstance(lazy_document_loading_compress_chunks, bool), (
            "config: lazy_document_loading_compress_chunks: must be a "
            f"boolean: {lazy_document_loading_compress_chunks}."
        )
        self.lazy_document_loading_compress_chunks: bool = (
            lazy_document_loading_compress_chunks
        )

        #
        # input_paths
        #
        self.input_paths: Optional[List[str]] = input_paths

        #
        # include_doc_paths
        #
        include_doc_paths = include_doc_paths or []
        assert isinstance(include_doc_paths, list), include_doc_paths
        for include_doc_path in include_doc_paths:
            try:
                validate_mask(include_doc_path)
            except SyntaxError as exception_:
                msg = f"config: include_doc_paths: {exception_}"
                raise ValueError(msg) from exception_
        self.include_doc_paths: List[str] = include_doc_paths

        #
        # exclude_doc_paths
        #
        exclude_doc_paths = exclude_doc_paths or []
        assert isinstance(exclude_doc_paths, list), exclude_doc_paths
        for exclude_doc_path in exclude_doc_paths:
            try:
                validate_mask(exclude_doc_path)
            except SyntaxError as exception_:
                msg = f"config: exclude_doc_paths: {exception_}"
                raise ValueError(msg) from exception_
        self.exclude_doc_paths: List[str] = exclude_doc_paths

        #
        # include_source_paths
        #
        include_source_paths = include_source_paths or []
        assert isinstance(include_source_paths, list), include_source_paths
        for include_source_path in include_source_paths:
            try:
                validate_mask(include_source_path)
            except SyntaxError as exception_:
                msg = f"config: include_source_paths: {exception_}"
                raise ValueError(msg) from exception_
        self.include_source_paths: List[str] = include_source_paths

        #
        # exclude_source_paths
        #
        exclude_source_paths = exclude_source_paths or []
        assert isinstance(exclude_source_paths, list), exclude_source_paths
        for exclude_source_path in exclude_source_paths:
            try:
                validate_mask(exclude_source_path)
            except SyntaxError as exception_:
                msg = f"config: exclude_source_paths: {exception_}"
                raise ValueError(msg) from exception_
        self.exclude_source_paths: List[str] = exclude_source_paths

        # Populated by validate_and_finalize() with the patterns read from
        # .gitignore, if any, so templates can tell those apart from the
        # excludes declared explicitly in the config.
        self.exclude_paths_from_gitignore: List[str] = []

        #
        # source_root_path
        #
        self.source_root_path: Optional[str] = source_root_path

        #
        # grammars - Grammar aliases.
        #
        self.grammars: Dict[str, str] = grammars or {}

        self.test_report_root_dict: Dict[str, str] = (
            test_report_root_dict if test_report_root_dict is not None else {}
        )
        self.source_nodes: List[SourceNodesEntry] = (
            source_nodes if source_nodes is not None else []
        )

        # Settings derived from the command-line parameters.

        # Common settings.
        self.output_dir: str = ProjectConfigDefault.DEFAULT_DIR_FOR_OUTPUT

        # Export action.
        self.export_output_html_root: str = os.path.join(
            self.output_dir, "html"
        )
        self.export_formats: Optional[List[str]] = None
        self.formats: List[Format] = (
            formats if formats is not None else ProjectConfig.default_formats()
        )
        self.export_included_documents: bool = False
        self.generate_bundle_document: bool = False
        self.filter_nodes: Optional[str] = None

        self.excel_export_fields: Optional[List[str]] = None

        assert isinstance(html2pdf_strict, bool), (
            "config: html2pdf_strict: "
            f"must be a True/False value: {html2pdf_strict}."
        )
        self.html2pdf_strict: bool = html2pdf_strict

        self.html2pdf_template: Optional[str] = html2pdf_template

        if html2pdf_forced_page_break_nodes is not None:
            assert isinstance(html2pdf_forced_page_break_nodes, list)
            assert len(html2pdf_forced_page_break_nodes) <= 10
        self.html2pdf_forced_page_break_nodes: List[str] = (
            html2pdf_forced_page_break_nodes or []
        )
        assert isinstance(html2pdf_disable_ssl_check, bool), (
            "config: html2pdf_disable_ssl_check: "
            f"must be a True/False value: {html2pdf_disable_ssl_check}."
        )
        self.html2pdf_disable_ssl_check: bool = html2pdf_disable_ssl_check

        validate_html_single_config(
            libraries=html_single_libraries,
            library_modes=html_single_library_modes,
            fonts=html_single_fonts,
            cdn_url=html_single_cdn_url,
            include_source_files=html_single_include_source_files,
        )
        self.html_single_libraries: str = html_single_libraries
        self.html_single_library_modes: Dict[str, str] = (
            dict(html_single_library_modes)
            if html_single_library_modes is not None
            else {}
        )
        self.html_single_fonts: str = html_single_fonts
        self.html_single_cdn_url: str = html_single_cdn_url.rstrip("/")
        self.html_single_include_source_files: bool = (
            html_single_include_source_files
        )

        self.bundle_document_uid: Optional[str] = bundle_document_uid
        self.bundle_document_version: Optional[str] = bundle_document_version
        self.bundle_document_date: Optional[str] = bundle_document_date

        self.traceability_matrix_relation_columns: Optional[
            List[Tuple[str, Optional[str]]]
        ] = traceability_matrix_relation_columns

        #
        # ReqIF
        #
        self.reqif_profile: str = reqif_profile

        assert isinstance(reqif_multiline_is_xhtml, bool), (
            reqif_multiline_is_xhtml
        )
        self.reqif_multiline_is_xhtml: bool = reqif_multiline_is_xhtml

        assert isinstance(reqif_enable_mid, bool), reqif_enable_mid
        self.reqif_enable_mid: bool = reqif_enable_mid

        if reqif_import_markup is not None:
            assert reqif_import_markup in SDocMarkup.ALL, (
                "config: reqif_import_markup: expected a valid markup: "
                f"({SDocMarkup.ALL}). Got: "
                f"'{reqif_import_markup}'."
            )

        self.reqif_import_markup: Optional[str] = reqif_import_markup

        #
        # auto_uid_mode: default is False. The True-case is used by the
        # manage/auto_uid command: the SDocNodeValidator will
        # not raise an exception if it sees a node with a missing UID.
        # Important for a special case:
        # The Manage UID command auto-generates the UID, so the field presence
        # validation has to be relaxed.
        # The GitHub issue report:
        # manage auto-uid: UID field REQUIRED True leads to an error
        # https://github.com/strictdoc-project/strictdoc/issues/1896
        #
        self.auto_uid_mode = False
        self.autouuid_include_sections: bool = False

        self.view: Optional[str] = None

        self.diff_git_revisions: Optional[str] = diff_git_revisions
        self.diff_dir_revisions: Optional[Tuple[str, str]] = diff_dir_revisions
        self.diff_page = False

        self.chromedriver: Optional[str] = chromedriver
        self.chrome_binary: Optional[str] = chrome_binary
        self.section_behavior: Optional[str] = section_behavior

        self.statistics_generator: Optional[str] = statistics_generator

        if document_line_width is not None:
            assert isinstance(document_line_width, int), document_line_width
            assert document_line_width >= 80, (
                f"config: document_line_width: minimum acceptable value is 80, "
                f"got: {document_line_width}."
            )
        self.document_line_width: Optional[int] = document_line_width

        self.user_plugin: Optional[StrictDocPlugin] = user_plugin

        self.custom_node_prefix_function: Optional[CustomNodePrefixFunction] = (
            custom_node_prefix_function
        )

        self.custom_node_uid_function: Optional[CustomNodeUidFunction] = (
            custom_node_uid_function
        )

        # Optional launcher logo path (absolute or workspace-relative).
        self.launcher_logo_path: Optional[str] = launcher_logo_path

        # Optional custom favicon path, project-relative. Validated and
        # resolved to an absolute path in validate_and_finalize().
        self.favicon_path: Optional[str] = favicon_path

        # Optional custom CSS path, project-relative. Validated and
        # resolved to an absolute path in validate_and_finalize().
        self.custom_css_path: Optional[str] = custom_css_path

        # Optional draw.io editor address, an http(s) URL. Validated in
        # validate_and_finalize().
        self.drawio_url: Optional[str] = drawio_url

        self.drawio_editor: str = drawio_editor

        # Optional local draw.io editor, project-relative or absolute.
        # Validated and resolved to an absolute path in
        # validate_and_finalize().
        self.drawio_path: Optional[str] = drawio_path

        # Optional gcovr HTML report location: an http(s) URL or a file path.
        # A file path is validated and resolved to an absolute path in
        # validate_and_finalize().
        self.gcovr_html_report: Optional[str] = gcovr_html_report

        self.config_last_update: Optional[datetime.datetime] = (
            _config_last_update
        )
        # Set by ProjectConfigLoader to the configuration file path resolved
        # from the --config option or the project directory.
        self.config_path: Optional[str] = None
        self.is_running_on_server: bool = False
        self.watch_enabled: bool = False

    @staticmethod
    def default_config() -> "ProjectConfig":
        return ProjectConfig()

    @staticmethod
    def _normalize_project_features(
        project_features: List[Union[str, Feature]],
    ) -> List[Union[str, Feature]]:
        """
        Validate project_features and expand the ALL_FEATURES sentinel.

        ALL_FEATURES expands into the ProjectFeature list without
        DEPRECATED_FEATURES, preserving any explicitly listed deprecated
        features and custom Feature instances.
        Called both from __init__ (a project_features constructor argument)
        and from validate_and_finalize() (a project_features attribute
        assigned after construction, as done by an extending create_config()
        function), since assigning the attribute directly bypasses __init__.
        """
        assert isinstance(project_features, list), (
            f"config: project_features: parameter must be an "
            f"array: '{project_features}'."
        )

        for feature in project_features:
            if isinstance(feature, Feature):
                continue
            assert feature in ProjectFeature.all(), (
                f"config: project_features: unknown feature declared: "
                f"'{feature}'."
            )

        if ProjectFeature.ALL_FEATURES in project_features:
            # A deprecated feature stays active only if the user lists it
            # explicitly. In that case, the deprecation warning is printed.
            explicit_deprecated_features = [
                feature_
                for feature_ in project_features
                if feature_ in DEPRECATED_FEATURES
            ]
            custom_features = [
                feature_
                for feature_ in project_features
                if isinstance(feature_, Feature)
            ]
            return [
                *(
                    feature_
                    for feature_ in ProjectFeature.all()
                    if feature_ not in DEPRECATED_FEATURES
                ),
                *explicit_deprecated_features,
                *custom_features,
            ]

        return project_features

    def resolve_custom_node_prefix(
        self,
        node: Union["SDocNode", "SDocDocument"],
        grammar_element: "GrammarElement",
        document: "SDocDocument",
        traceability_index: "TraceabilityIndex",
    ) -> Optional[str]:
        """
        @relation(SDOC-LLR-209, scope=function)
        """
        if self.custom_node_prefix_function is None:
            return None
        return self.custom_node_prefix_function(
            node, grammar_element, document, traceability_index, self
        )

    def resolve_custom_node_uid(
        self,
        prefix: str,
        next_number: int,
        *,
        node: Union["SDocNode", "SDocDocument"],
        grammar_element: "GrammarElement",
        document: "SDocDocument",
        traceability_index: "TraceabilityIndex",
    ) -> Optional[str]:
        """
        @relation(SDOC-LLR-210, scope=function)
        """
        if self.custom_node_uid_function is None:
            return None
        return self.custom_node_uid_function(
            prefix,
            next_number,
            node,
            grammar_element,
            document,
            traceability_index,
            self,
        )

    @staticmethod
    def default_formats() -> List["Format"]:
        # Imported locally to avoid a circular import: each Format module
        # imports generator/writer classes that, transitively, import
        # ProjectConfig itself.
        from strictdoc.features.doxygen.doxygen_format import (  # noqa: PLC0415
            DoxygenFormat,
        )
        from strictdoc.features.html2pdf.html2pdf_format import (  # noqa: PLC0415
            HTML2PDFFormat,
        )
        from strictdoc.formats.excel.export.excel_format import (  # noqa: PLC0415
            ExcelFormat,
        )
        from strictdoc.formats.gcov.gcov_format import (  # noqa: PLC0415
            GCovJSONFormat,
        )
        from strictdoc.formats.json.json_format import (  # noqa: PLC0415
            JSONFormat,
        )
        from strictdoc.formats.markdown.markdown_format import (  # noqa: PLC0415
            MarkdownFormat,
        )
        from strictdoc.formats.reqif.reqif_format import (  # noqa: PLC0415
            ReqIFFormat,
        )
        from strictdoc.formats.rst.rst_format import (  # noqa: PLC0415
            RSTFormat,
        )
        from strictdoc.formats.sdoc.sdoc_format import (  # noqa: PLC0415
            SDocFormat,
        )
        from strictdoc.formats.sdoc_source_code.test_reports.junit_xml_format import (  # noqa: PLC0415
            JUnitXMLFormat,
        )
        from strictdoc.formats.sdoc_source_code.test_reports.robot_xml_format import (  # noqa: PLC0415
            RobotXMLFormat,
        )
        from strictdoc.formats.spdx.spdx_format import (  # noqa: PLC0415
            SPDXFormat,
        )
        from strictdoc.html.html_format import (  # noqa: PLC0415
            HTMLFormat,
        )

        return [
            HTMLFormat(),
            HTML2PDFFormat(),
            RSTFormat(),
            ExcelFormat(),
            ReqIFFormat(),
            SDocFormat(),
            MarkdownFormat(),
            DoxygenFormat(),
            SPDXFormat(),
            JUnitXMLFormat(),
            GCovJSONFormat(),
            RobotXMLFormat(),
            JSONFormat(),
        ]

    @staticmethod
    def _builtin_features_by_handle() -> Dict[str, Feature]:
        # Imported locally to avoid a circular import, mirroring
        # default_formats() above.
        from strictdoc.features.project_statistics.feature import (  # noqa: PLC0415
            ProjectStatisticsFeature,
        )
        from strictdoc.features.tree_map.feature import (  # noqa: PLC0415
            TreeMapFeature,
        )

        return {
            feature.HANDLE: feature
            for feature in [
                ProjectStatisticsFeature(),
                TreeMapFeature(),
            ]
        }

    def get_features(self) -> List[Feature]:
        """
        Resolve self.project_features into Feature instances.

        Resolve self.project_features (a mix of built-in string handles and
        directly-registered Feature instances) into concrete Feature
        instances. A string handle that isn't backed by a built-in Feature
        yet (i.e. most ProjectFeature enum members, which have not been
        migrated to the Feature abstraction) resolves to nothing here.
        """
        builtin_features_by_handle = ProjectConfig._builtin_features_by_handle()
        resolved_features: List[Feature] = []
        for feature in self.project_features:
            if isinstance(feature, Feature):
                resolved_features.append(feature)
            elif feature in builtin_features_by_handle:
                resolved_features.append(builtin_features_by_handle[feature])
        return resolved_features

    def get_feature(self, handle: str) -> Optional[Feature]:
        for feature in self.get_features():
            if handle == feature.HANDLE:
                return feature
        return None

    def get_editable_document_extensions(self) -> List[str]:
        """
        Return the file extensions that a new or edited document may use.

        File extensions a new/edited document may use, i.e. the union of
        supported_extensions() from every format in self.formats that
        supports_edit(). Computed live from self.formats so that adding or
        removing a format changes the accepted extensions without any
        further code changes.
        """
        extensions: List[str] = []
        for format_ in self.formats:
            if not format_.supports_edit():
                continue
            for extension in format_.supported_extensions():
                if extension not in extensions:
                    extensions.append(extension)
        return extensions

    # Some server command settings can override the project config settings.
    def integrate_server_config(
        self, server_config: ServerCLICommandConfig
    ) -> None:
        self.is_running_on_server = True
        self.watch_enabled = server_config.watch
        if (server_host_ := server_config.host) is not None:
            self.server_host = server_host_
        if (server_port_ := server_config.port) is not None:
            self.server_port = server_port_

        self.input_paths = [server_config.get_full_input_path()]
        if self.source_root_path is None:
            source_root_path = self.input_paths[0]
            # If the input argument is a relative path, convert it to an
            # absolute path.
            source_root_path = os.path.abspath(source_root_path)
            source_root_path = source_root_path.rstrip("/")
            self.source_root_path = source_root_path

        # When setting the output dir, the CLI argument takes precedence.
        output_dir = self.output_dir
        if server_config.output_path is not None:
            output_dir = server_config.output_path
        elif output_dir == ProjectConfigDefault.DEFAULT_DIR_FOR_OUTPUT:
            output_dir = "./output/server"
        self.output_dir = output_dir

        self.export_output_html_root = os.path.join(output_dir, "html")

        # If a custom cache folder is not specified in the config, adjust the
        # cache folder to be located in the output folder.
        if self.dir_for_sdoc_cache.startswith(
            ProjectConfigDefault.DEFAULT_DIR_FOR_SDOC_CACHE
        ):
            self.dir_for_sdoc_cache = os.path.join(
                output_dir, "_cache", __version__
            )

        self.export_formats = ["html"]
        self.generate_bundle_document = False
        self.export_included_documents = True

    def integrate_export_config(
        self, export_config: ExportCLICommandConfig
    ) -> None:
        if export_config.project_title is not None:
            self.project_title = export_config.project_title

        self.input_paths = export_config.input_paths
        if self.source_root_path is None:
            source_root_path = export_config.input_paths[0]
            # If the input argument is a relative path, convert it to an
            # absolute path.
            source_root_path = os.path.abspath(source_root_path)
            source_root_path = source_root_path.rstrip("/")
            self.source_root_path = source_root_path

        #
        # Adjust the default output dir to the user-provided dir if needed.
        #
        output_dir = self.output_dir
        if export_config.output_dir is not None:
            output_dir = export_config.output_dir
        if not os.path.isabs(output_dir):
            cwd = str(Path.cwd())
            output_dir = os.path.join(cwd, output_dir)
        self.output_dir = output_dir

        # If a custom cache folder is not specified in the config, adjust the
        # cache folder to be located in the output folder.
        if self.dir_for_sdoc_cache.startswith(
            ProjectConfigDefault.DEFAULT_DIR_FOR_SDOC_CACHE
        ):
            self.dir_for_sdoc_cache = os.path.join(
                output_dir, "_cache", __version__
            )

        self.export_output_html_root = os.path.join(self.output_dir, "html")
        self.export_formats = list(export_config.formats)
        # The single-file export packs the files of the HTML export.
        if (
            HTML_SINGLE_HANDLE in self.export_formats
            and "html" not in self.export_formats
        ):
            self.export_formats.insert(0, "html")
        self.export_included_documents = export_config.included_documents
        self.generate_bundle_document = export_config.generate_bundle_document
        self.filter_nodes = export_config.filter_nodes
        self.excel_export_fields = export_config.fields
        self.view = export_config.view

        if ProjectFeature.DIFF in self.project_features:
            if export_config.generate_diff_git is not None:
                self.diff_git_revisions = export_config.generate_diff_git
                self.diff_page = True
            if export_config.generate_diff_dirs is not None:
                self.diff_dir_revisions = export_config.generate_diff_dirs
                self.diff_page = True

        self.chromedriver = export_config.chromedriver
        self.chrome_binary = export_config.chrome_binary
        # If enabled in project config, keep it enabled unless explicitly
        # requested via CLI (which can only enable it as well).
        if export_config.disable_ssl_check:
            self.html2pdf_disable_ssl_check = True

        # The command-line options of the single-file export override the
        # project config.
        if export_config.html_single_libraries is not None:
            self.html_single_libraries = export_config.html_single_libraries
            self.html_single_library_modes = {}
        if export_config.html_single_fonts is not None:
            self.html_single_fonts = export_config.html_single_fonts
        if export_config.html_single_include_source_files:
            self.html_single_include_source_files = True

        if (
            export_config.enable_mathjax
            and ProjectFeature.MATHJAX not in self.project_features
        ):
            self.project_features.append(ProjectFeature.MATHJAX)

        if export_config.reqif_profile is not None:
            self.reqif_profile = export_config.reqif_profile

        # If the TOML file sets this to True, ignore what is in CLI.
        if not self.reqif_multiline_is_xhtml:
            self.reqif_multiline_is_xhtml = (
                export_config.reqif_multiline_is_xhtml
            )
        if not self.reqif_enable_mid:
            self.reqif_enable_mid = export_config.reqif_enable_mid

    def validate_and_finalize(self) -> None:
        # project_features may have been reassigned after __init__ (an
        # extending create_config() function commonly does
        # `config.project_features = [...]`), which bypasses the
        # ALL_FEATURES expansion normally done in __init__. Re-normalize it
        # here so every loading path ends up with the same expanded state.
        self.project_features = ProjectConfig._normalize_project_features(
            self.project_features
        )

        project_path = self.get_project_root_path()

        #
        # Validate source nodes config.
        #
        if (
            len(self.source_nodes) > 0
            and ProjectFeature.REQUIREMENT_TO_SOURCE_TRACEABILITY
            not in self.project_features
        ):
            print(  # noqa: T201
                "warning: defining source_nodes without enabling REQUIREMENT_TO_SOURCE_TRACEABILITY "
                "has no effect"
            )

        if ProjectFeature.SOURCE_FILE_LANGUAGE_PARSERS in self.project_features:
            print(  # noqa: T201
                "info: the SOURCE_FILE_LANGUAGE_PARSERS feature is no longer "
                "experimental and is now enabled by default. "
                "It can be safely removed from the project configuration."
            )

        if ProjectFeature.MATHJAX in self.project_features:
            DEPRECATION_ENGINE.add_message(
                "MATHJAX_feature_deprecated",
                "The MATHJAX feature is now enabled by default and no longer "
                "needs to be listed in the project configuration. "
                "Please remove it from the project_features list in your "
                "strictdoc_config.py file.",
            )

        if ProjectFeature.MERMAID in self.project_features:
            DEPRECATION_ENGINE.add_message(
                "MERMAID_feature_deprecated",
                "The MERMAID feature is now enabled by default and no longer "
                "needs to be listed in the project configuration. "
                "Please remove it from the project_features list in your "
                "strictdoc_config.py file.",
            )

        #
        # Validate HTML2PDF template path.
        #
        if (html2pdf_template := self.html2pdf_template) is not None:
            assert not os.path.isabs(html2pdf_template)
            if project_path is not None:
                html2pdf_template = os.path.join(
                    project_path, html2pdf_template
                )
            if not Path(html2pdf_template).is_file():
                msg = (
                    "config: html2pdf_template: "
                    f"invalid path to a template file: {html2pdf_template}."
                )
                raise ValueError(msg)

        #
        # Validate favicon path.
        #
        if (favicon_path := self.favicon_path) is not None:
            assert not os.path.isabs(favicon_path)
            if project_path is not None:
                favicon_path = os.path.join(project_path, favicon_path)
            if not Path(favicon_path).is_file():
                msg = (
                    "config: favicon_path: "
                    f"invalid path to a favicon file: {favicon_path}."
                )
                raise ValueError(msg)
            self.favicon_path = favicon_path

        #
        # Validate custom CSS path.
        #
        if (custom_css_path := self.custom_css_path) is not None:
            assert not os.path.isabs(custom_css_path)
            if project_path is not None:
                custom_css_path = os.path.join(project_path, custom_css_path)
            if not Path(custom_css_path).is_file():
                msg = (
                    "config: custom_css_path: "
                    f"invalid path to a CSS file: {custom_css_path}."
                )
                raise ValueError(msg)
            self.custom_css_path = custom_css_path

        #
        # Validate the draw.io editor address.
        #
        if (drawio_url := self.drawio_url) is not None and not is_valid_url(
            drawio_url
        ):
            msg = (
                "config: drawio_url: "
                f"must be an http or https URL: {drawio_url}."
            )
            raise ValueError(msg)

        #
        # Validate the draw.io editor source.
        #
        if self.drawio_editor not in DRAWIO_EDITORS:
            msg = (
                "config: drawio_editor: "
                f"must be one of {', '.join(DRAWIO_EDITORS)}: "
                f"{self.drawio_editor}."
            )
            raise ValueError(msg)
        if self.is_drawio_editor_local() and self.drawio_url is not None:
            msg = (
                "config: drawio_url cannot be used together with a local "
                "draw.io editor (drawio_editor or drawio_path)."
            )
            raise ValueError(msg)
        if (drawio_path := self.drawio_path) is not None:
            if project_path is not None and not os.path.isabs(drawio_path):
                drawio_path = os.path.join(project_path, drawio_path)
            drawio_path = os.path.abspath(drawio_path)
            if Path(drawio_path).is_dir():
                if not Path(os.path.join(drawio_path, "index.html")).is_file():
                    msg = (
                        "config: drawio_path: "
                        "the folder of the draw.io editor has no index.html: "
                        f"{drawio_path}."
                    )
                    raise ValueError(msg)
                # The editor folder has Markdown and JavaScript files of its
                # own. Inside the project, they are not documents or source
                # files of the project.
                if project_path is not None and is_path_in_directory(
                    drawio_path, project_path
                ):
                    editor_mask = (
                        "/"
                        + Path(
                            os.path.relpath(drawio_path, project_path)
                        ).as_posix()
                        + "/"
                    )
                    self.exclude_doc_paths.append(editor_mask)
                    self.exclude_source_paths.append(editor_mask)
            elif not zipfile.is_zipfile(drawio_path):
                msg = (
                    "config: drawio_path: "
                    "must be the draw.war file of a draw.io release or the "
                    f"folder unpacked from it: {drawio_path}."
                )
                raise ValueError(msg)
            self.drawio_path = drawio_path

        #
        # Validate the gcovr HTML report path. A URL is used as-is.
        #
        if (
            gcovr_html_report := self.gcovr_html_report
        ) is not None and not is_valid_url(gcovr_html_report):
            if project_path is not None and not os.path.isabs(
                gcovr_html_report
            ):
                gcovr_html_report = os.path.join(
                    project_path, gcovr_html_report
                )
            if not Path(gcovr_html_report).is_file():
                msg = (
                    "config: gcovr_html_report: "
                    "invalid path to a gcovr HTML report file: "
                    f"{gcovr_html_report}."
                )
                raise ValueError(msg)
            self.gcovr_html_report = os.path.abspath(gcovr_html_report)

        #
        # Validate path to Chrome Driver.
        #
        if (chromedriver := self.chromedriver) is not None and not Path(
            chromedriver
        ).is_file():
            msg = f"config: chromedriver: not found at path: {chromedriver}."
            raise ValueError(msg)

        #
        # Validate path to Chrome binary.
        #
        if (chrome_binary := self.chrome_binary) is not None and not Path(
            chrome_binary
        ).is_file():
            msg = f"config: chrome_binary: not found at path: {chrome_binary}."
            raise ValueError(msg)

        #
        # Resolve the source root path.
        #
        if Path(project_path).is_dir():
            source_root_path = self.source_root_path
            if source_root_path is not None:
                original_source_root_path = source_root_path
                if not os.path.isabs(source_root_path):
                    source_root_path = os.path.join(
                        project_path, source_root_path
                    )
                    source_root_path = os.path.abspath(source_root_path)
                if not Path(source_root_path).is_dir():
                    msg = (
                        "config: "
                        "source_root_path: "
                        f"Provided path does not exist: "
                        f"{original_source_root_path}."
                    )
                    raise ValueError(msg)
                self.source_root_path = source_root_path

        #
        # Read exclude paths from .gitignore. Add them to the user project's
        # both SDoc and source file search paths.
        #
        path_to_gitignore = os.path.join(project_path, ".gitignore")
        if Path(path_to_gitignore).is_file():
            patterns = ["/.git/"]

            # utf-8-sig strips the UTF-8 BOM that some editors write at the
            # start of the file. Without it, the first pattern starts with an
            # invisible \ufeff and fails the path mask validation.
            with Path(path_to_gitignore).open(encoding="utf-8-sig") as f:
                for line_ in f:
                    line = line_.strip()
                    if not line or line.startswith("#"):
                        continue
                    # Ignore !-negated gitignores for now or reimplement
                    # using a dedicated gitignore Python library.
                    if line.startswith("!"):
                        continue
                    patterns.append(line)

            self.exclude_paths_from_gitignore = patterns
            self.exclude_doc_paths.extend(patterns)
            self.exclude_source_paths.extend(patterns)

        #
        # Validate that the provided grammar shortcuts all point to existing
        # grammar files.
        #
        for grammar_alias_, grammar_path_ in list(self.grammars.items()):
            assert grammar_alias_.startswith("@"), (
                "Grammar alias must start with an '@' character."
            )
            assert "." not in grammar_alias_, (
                "Grammar alias must not contain any . characters."
            )
            assert Path(os.path.join(project_path, grammar_path_)).is_file(), (
                "Grammar path must point to an existing path relative to the "
                f"project config file: {grammar_path_}."
            )
            if grammar_path_.startswith("./"):
                self.grammars[grammar_alias_] = grammar_path_.removeprefix("./")

    def is_feature_activated(self, feature: ProjectFeature) -> bool:
        return feature in self.project_features

    def get_favicon_variant(self) -> str:
        return resolve_favicon_variant(
            self.environment, self.is_running_on_server
        )

    def get_custom_favicon_path(self) -> Optional[str]:
        return self.favicon_path

    def get_favicon_filename(self) -> str:
        custom_favicon_path = self.get_custom_favicon_path()
        if custom_favicon_path is None:
            return "favicon.svg"
        return "favicon" + os.path.splitext(custom_favicon_path)[1]

    def get_favicon_mime_type(self) -> str:
        custom_favicon_path = self.get_custom_favicon_path()
        if custom_favicon_path is None:
            return "image/svg+xml"
        mime_type, _ = mimetypes.guess_type(custom_favicon_path)
        return mime_type or "application/octet-stream"

    def get_custom_css_filename(self) -> str:
        # The fixed name under which the custom CSS file (custom_css_path)
        # is copied to the static assets output directory and linked from
        # base.jinja.html. A fixed name avoids collisions with StrictDoc's
        # own stylesheets.
        return "custom.css"

    def is_activated_table_screen(self) -> bool:
        return ProjectFeature.TABLE_SCREEN in self.project_features

    def is_activated_trace_screen(self) -> bool:
        return ProjectFeature.TRACEABILITY_SCREEN in self.project_features

    def is_activated_deep_trace_screen(self) -> bool:
        return ProjectFeature.DEEP_TRACEABILITY_SCREEN in self.project_features

    def is_activated_project_statistics(self) -> bool:
        return (
            self.get_feature(ProjectFeature.PROJECT_STATISTICS_SCREEN)
            is not None
        )

    def is_activated_requirements_to_source_traceability(self) -> bool:
        return (
            ProjectFeature.REQUIREMENT_TO_SOURCE_TRACEABILITY
            in self.project_features
        )

    def is_activated_requirements_coverage(self) -> bool:
        return (
            ProjectFeature.TRACEABILITY_MATRIX_SCREEN in self.project_features
        )

    def is_activated_search(self) -> bool:
        return (
            self.is_running_on_server
            and ProjectFeature.SEARCH in self.project_features
        )

    def is_activated_html2pdf(self) -> bool:
        return ProjectFeature.HTML2PDF in self.project_features

    def is_activated_diff(self) -> bool:
        return ProjectFeature.DIFF in self.project_features

    def is_activated_reqif(self) -> bool:
        return ProjectFeature.REQIF in self.project_features

    def is_activated_drawio(self) -> bool:
        return (
            self.is_running_on_server
            and ProjectFeature.DRAWIO in self.project_features
        )

    def is_drawio_editor_local(self) -> bool:
        return self.drawio_editor == "local" or self.drawio_path is not None

    def get_drawio_url(self) -> str:
        """
        @relation(SDOC-LLR-230, SDOC-LLR-233, scope=function)
        """
        if self.is_drawio_editor_local():
            return DRAWIO_LOCAL_EDITOR_URL
        if self.drawio_url is not None:
            return self.drawio_url
        return ProjectConfigDefault.DEFAULT_DRAWIO_URL

    def is_activated_mathjax(self) -> bool:
        # FIXME: Refactor Jinja templates to not rely on the MathJax feature
        # flag, since MathJax is now a stable feature that is always included in
        # the static assets.
        return True

    def is_activated_mermaid(self) -> bool:
        # FIXME: Refactor Jinja templates to not rely on the Mermaid feature
        # flag, since Mermaid is now a stable feature that is always included
        # in the static assets.
        return True

    def get_html_single_library_mode(self, library: str) -> str:
        """
        Return the mode of a library in the single-file HTML export: the
        per-library mode if configured, else the mode for all libraries.
        """
        return self.html_single_library_modes.get(
            library, self.html_single_libraries
        )

    def is_activated_plantuml(self) -> bool:
        # FIXME: Refactor Jinja templates to not rely on the PlantUML feature
        # flag, since PlantUML is now a stable feature that is always
        # included in the static assets.
        return True

    def get_project_root_path(self) -> str:
        if self.input_paths is not None and len(self.input_paths) > 0:
            return self.input_paths[0]
        raise NotImplementedError

    def get_strictdoc_root_path(self) -> str:
        return self.environment.path_to_strictdoc

    def get_path_to_cache_dir(self) -> str:
        return self.dir_for_sdoc_cache

    def get_static_files_paths(self) -> List[str]:
        return self.environment.get_static_files_paths()

    def get_project_hash(self) -> str:
        assert self.input_paths is not None
        assert len(self.input_paths) > 0
        return get_md5(self.input_paths[0])

    def get_relevant_source_nodes_entry(
        self, path_to_file: str
    ) -> Optional[SourceNodesEntry]:
        """
        Get relevant source_nodes config item for a given source code file.

        Returns data for the first entry from source_nodes that is a parent path of path_to_file.
        If path_to_file is absolute, source node config entries are assumed to be in the source_root_path.
        """

        source_root_path = self.source_root_path
        assert source_root_path is not None

        # Without source nodes, no entry can match. The export calls this
        # method for every source file, and the path checks below cost about
        # 7 ms for the 1,564 source files of the StrictDoc repository.
        if len(self.source_nodes) == 0:
            return None

        assert Path(source_root_path).exists(), source_root_path

        source_file_path = Path(path_to_file)
        for sdoc_source_config_entry_ in self.source_nodes:
            # FIXME: Move the setting of full paths to .finalize() of this config
            #        class when it is implemented.
            if sdoc_source_config_entry_.full_path is None:
                sdoc_source_config_entry_.full_path = Path(
                    source_root_path
                ) / Path(sdoc_source_config_entry_.path)

            if source_file_path.is_absolute():
                if (
                    sdoc_source_config_entry_.full_path
                    in source_file_path.parents
                ):
                    return sdoc_source_config_entry_
            else:
                if (
                    Path(sdoc_source_config_entry_.path)
                    in source_file_path.parents
                ):
                    return sdoc_source_config_entry_

        return None


class ProjectConfigLoader:
    @classmethod
    def load(
        cls, input_path: str, output_dir: Optional[str] = None
    ) -> ProjectConfig:
        assert Path(input_path).exists(), input_path
        project_config: ProjectConfig = cls.load_from_path_or_get_default(
            path_to_config=input_path
        )
        project_config.input_paths = [input_path]
        if output_dir is not None:
            project_config.output_dir = output_dir
        project_config.validate_and_finalize()
        return project_config

    @classmethod
    def load_using_export_config(
        cls,
        export_config: ExportCLICommandConfig,
    ) -> ProjectConfig:
        path_to_config = export_config.get_path_to_config()
        project_config: ProjectConfig = cls.load_from_path_or_get_default(
            path_to_config=path_to_config
        )
        project_config.integrate_export_config(export_config)
        project_config.validate_and_finalize()
        return project_config

    @classmethod
    def load_using_server_config(
        cls,
        server_config: ServerCLICommandConfig,
    ) -> ProjectConfig:
        path_to_config = server_config.get_path_to_config()
        project_config: ProjectConfig = cls.load_from_path_or_get_default(
            path_to_config=path_to_config
        )
        project_config.integrate_server_config(server_config)
        project_config.validate_and_finalize()
        return project_config

    @classmethod
    def load_using_convert_config(
        cls,
        convert_config: ConvertCLICommandConfig,
    ) -> ProjectConfig:
        path_to_config = convert_config.get_path_to_config()
        project_config: ProjectConfig = cls.load_from_path_or_get_default(
            path_to_config=path_to_config
        )
        project_config.input_paths = [str(Path.cwd())]
        project_config.validate_and_finalize()
        return project_config

    @classmethod
    def load_using_manage_autouid_config(
        cls,
        manage_autouid_config: ManageAutoUIDCLICommandConfig,
    ) -> ProjectConfig:
        path_to_config = manage_autouid_config.get_path_to_config()

        project_config: ProjectConfig = cls.load_from_path_or_get_default(
            path_to_config=path_to_config
        )

        # FIXME: Encapsulate all this in project_config.integrate_manage_autouid_config(),
        #        following the example of integrate_export_config().
        project_config.input_paths = [manage_autouid_config.input_path]
        if project_config.source_root_path is None:
            project_config.source_root_path = str(
                Path(manage_autouid_config.input_path).resolve()
            )
        project_config.auto_uid_mode = True
        project_config.autouuid_include_sections = (
            manage_autouid_config.include_sections
        )

        # FIXME: Traceability Index is coupled with HTML output.
        project_config.export_output_html_root = "NOT_RELEVANT"

        project_config.validate_and_finalize()

        return project_config

    @classmethod
    def load_using_format_config(
        cls,
        format_config: FormatCLICommandConfig,
    ) -> "ProjectConfig":
        path_to_config = format_config.get_path_to_config()

        project_config: ProjectConfig = cls.load_from_path_or_get_default(
            path_to_config=path_to_config
        )

        project_config.input_paths = [format_config.input_path]
        if project_config.source_root_path is None:
            project_config.source_root_path = str(
                Path(format_config.input_path).resolve()
            )

        # FIXME: Traceability Index is coupled with HTML output.
        project_config.export_output_html_root = "NOT_RELEVANT"

        project_config.validate_and_finalize()

        return project_config

    @classmethod
    def load_using_manage_new_config(
        cls,
        manage_new_config: ManageNewCLICommandConfig,
    ) -> "ProjectConfig":
        path_to_config = manage_new_config.get_path_to_config()

        project_config: ProjectConfig = cls.load_from_path_or_get_default(
            path_to_config=path_to_config
        )

        project_config.input_paths = [manage_new_config.project_root_path]
        if project_config.source_root_path is None:
            project_config.source_root_path = str(
                Path(manage_new_config.project_root_path).resolve()
            )

        # FIXME: Traceability Index is coupled with HTML output.
        project_config.export_output_html_root = "NOT_RELEVANT"

        project_config.validate_and_finalize()

        return project_config

    @classmethod
    def load_using_manage_assets_config(
        cls,
        manage_assets_config: ManageAssetsCLICommandConfig,
    ) -> ProjectConfig:
        path_to_config = manage_assets_config.get_path_to_config()

        project_config: ProjectConfig = cls.load_from_path_or_get_default(
            path_to_config=path_to_config
        )

        # FIXME: Encapsulate all this in project_config.integrate_manage_assets_config(),
        #        following the example of integrate_export_config().
        project_config.input_paths = [manage_assets_config.input_path]
        project_config.source_root_path = str(
            Path(manage_assets_config.input_path).resolve()
        )

        # FIXME: Traceability Index is coupled with HTML output.
        project_config.export_output_html_root = "NOT_RELEVANT"

        project_config.validate_and_finalize()

        return project_config

    @staticmethod
    def load_from_path_or_get_default(
        *,
        path_to_config: str,
    ) -> ProjectConfig:
        if not Path(path_to_config).exists():
            return ProjectConfig.default_config()
        if Path(path_to_config).is_dir():
            path_to_config_dir = path_to_config
            # Prefer the Python config file when both are present.
            path_to_py_config = os.path.join(
                path_to_config_dir, "strictdoc_config.py"
            )
            path_to_toml_config = os.path.join(
                path_to_config_dir, "strictdoc.toml"
            )

            if Path(path_to_py_config).is_file():
                path_to_config = path_to_py_config
            elif Path(path_to_toml_config).is_file():
                path_to_config = path_to_toml_config

        if not Path(path_to_config).is_file():
            return ProjectConfig.default_config()

        if path_to_config.endswith(".py"):
            project_config = ProjectConfigLoader.load_from_python(
                config_py_path=path_to_config
            )
            project_config.config_path = os.path.abspath(path_to_config)
            return project_config

        try:
            config_content = toml.load(path_to_config)
        except toml.decoder.TomlDecodeError as exception:
            msg = (
                f"Could not parse the config file {path_to_config}: "
                f"{exception}."
            )
            raise StrictDocException(msg) from None
        except Exception as exception:  # pragma: no cover
            raise AssertionError from exception

        DEPRECATION_ENGINE.add_message(
            "DEPRECATED_CONFIG_TOML",
            (
                "WARNING: StrictDoc TOML configuration format is deprecated. "
                "Replace the TOML config file with a Python config file.\n\n"
                "See the migration guide for mode details:\n\n"
                "https://strictdoc.readthedocs.io/en/stable/?a=SECTION-UG-MIGRATE-CONFIG-2025-Q4"
            ),
        )

        config_last_update = get_file_modification_time(path_to_config)

        project_config = ProjectConfigLoader._load_from_dictionary(
            config_dict=config_content,
            config_last_update=config_last_update,
        )
        project_config.config_path = os.path.abspath(path_to_config)
        return project_config

    @staticmethod
    def load_from_python(*, config_py_path: str) -> ProjectConfig:
        module = import_from_path(config_py_path)
        create_config_function = module.create_config
        assert isinstance(create_config_function, types.FunctionType), type(
            create_config_function
        )
        project_config = create_config_function()
        assert isinstance(project_config, ProjectConfig)
        project_config.config_last_update = get_file_modification_time(
            config_py_path
        )
        return project_config

    @staticmethod
    def _load_from_dictionary(
        *,
        config_dict: Dict[str, Any],
        config_last_update: Optional[datetime.datetime],
    ) -> ProjectConfig:
        project_title = ProjectConfigDefault.DEFAULT_PROJECT_TITLE
        dir_for_sdoc_assets = ProjectConfigDefault.DEFAULT_DIR_FOR_SDOC_ASSETS
        dir_for_sdoc_cache = ProjectConfigDefault.DEFAULT_DIR_FOR_SDOC_CACHE
        project_features: List[Union[str, Feature]] = list(
            ProjectConfigDefault.DEFAULT_FEATURES
        )
        server_host = ProjectConfigDefault.DEFAULT_SERVER_HOST
        server_port = ProjectConfigDefault.DEFAULT_SERVER_PORT
        lazy_document_loading_threshold = (
            ProjectConfigDefault.DEFAULT_LAZY_DOCUMENT_LOADING_THRESHOLD
        )
        include_doc_paths: List[str] = []
        exclude_doc_paths: List[str] = []
        source_root_path = None
        include_source_paths: List[str] = []
        exclude_source_paths: List[str] = []
        test_report_root_dict: Dict[str, str] = {}
        source_nodes: List[SourceNodesEntry] = []
        html2pdf_strict: bool = False
        html2pdf_template: Optional[str] = None
        custom_css_path: Optional[str] = None
        bundle_document_version = (
            ProjectConfigDefault.DEFAULT_BUNDLE_DOCUMENT_VERSION
        )
        bundle_document_date = (
            ProjectConfigDefault.DEFAULT_BUNDLE_DOCUMENT_COMMIT_DATE
        )

        traceability_matrix_relation_columns: Optional[
            List[Tuple[str, Optional[str]]]
        ] = None
        reqif_profile = ReqIFProfile.P01_SDOC
        reqif_multiline_is_xhtml = False
        reqif_enable_mid = False
        reqif_import_markup: Optional[str] = None
        chromedriver: Optional[str] = None
        chrome_binary: Optional[str] = None
        html2pdf_disable_ssl_check: bool = False

        section_behavior: str = ProjectConfigDefault.DEFAULT_SECTION_BEHAVIOR
        statistics_generator: Optional[str] = None
        document_line_width: Optional[int] = None

        if "project" in config_dict:
            project_content = config_dict["project"]
            project_title = project_content.get("title", project_title)
            dir_for_sdoc_assets = project_content.get(
                "html_assets_strictdoc_dir", dir_for_sdoc_assets
            )
            dir_for_sdoc_cache = project_content.get(
                "cache_dir", dir_for_sdoc_cache
            )

            project_features = project_content.get("features", project_features)

            statistics_generator = project_content.get(
                "statistics_generator", statistics_generator
            )

            include_doc_paths = project_content.get(
                "include_doc_paths", include_doc_paths
            )

            exclude_doc_paths = project_content.get(
                "exclude_doc_paths", exclude_doc_paths
            )

            source_root_path = project_content.get(
                "source_root_path", source_root_path
            )

            include_source_paths = project_content.get(
                "include_source_paths", include_source_paths
            )

            exclude_source_paths = project_content.get(
                "exclude_source_paths", exclude_source_paths
            )

            html2pdf_strict = project_content.get(
                "html2pdf_strict", html2pdf_strict
            )

            html2pdf_template = project_content.get(
                "html2pdf_template", html2pdf_template
            )

            custom_css_path = project_content.get(
                "custom_css_path", custom_css_path
            )

            bundle_document_version = project_content.get(
                "bundle_document_version", bundle_document_version
            )

            bundle_document_date = project_content.get(
                "bundle_document_date", bundle_document_date
            )

            traceability_matrix_relation_columns_config: Optional[List[str]] = (
                project_content.get(
                    "traceability_matrix_relation_columns", None
                )
            )
            if traceability_matrix_relation_columns_config is not None:
                assert isinstance(
                    traceability_matrix_relation_columns_config, list
                )
                traceability_matrix_relation_columns = []
                for (
                    relation_column_string_
                ) in traceability_matrix_relation_columns_config:
                    relation_tuple = parse_relation_tuple(
                        relation_column_string_
                    )
                    assert relation_tuple is not None
                    traceability_matrix_relation_columns.append(relation_tuple)

            chromedriver = project_content.get("chromedriver", chromedriver)

            chrome_binary = project_content.get("chrome_binary", chrome_binary)

            html2pdf_disable_ssl_check = project_content.get(
                "html2pdf_disable_ssl_check", html2pdf_disable_ssl_check
            )

            if (
                test_report_root_dict_ := project_content.get(
                    "test_report_root_dict", None
                )
            ) is not None:
                assert isinstance(test_report_root_dict_, list), (
                    test_report_root_dict
                )
                for test_report_root_entry_ in test_report_root_dict_:
                    assert isinstance(test_report_root_entry_, dict)
                    test_report_root_dict.update(test_report_root_entry_)

            section_behavior = project_content.get(
                "section_behavior", section_behavior
            )
            assert section_behavior in ("[SECTION]", "[[SECTION]]")

            document_line_width = project_content.get(
                "document_line_width", document_line_width
            )

            if "source_nodes" in project_content:
                source_nodes_config = project_content["source_nodes"]
                assert isinstance(source_nodes_config, list)
                for item_ in source_nodes_config:
                    source_node_path = next(iter(item_))
                    source_node_item = item_[source_node_path]
                    source_nodes.append(
                        SourceNodesEntry(
                            path=source_node_path,
                            uid=source_node_item["uid"],
                            node_type=source_node_item["node_type"],
                            sdoc_to_source_map=source_node_item.get("map", {}),
                        )
                    )

        if "server" in config_dict:
            server_content = config_dict["server"]
            server_host = server_content.get("host", server_host)
            server_port = server_content.get("port", server_port)
            lazy_document_loading_threshold = server_content.get(
                "lazy_document_loading_threshold",
                lazy_document_loading_threshold,
            )

        if "reqif" in config_dict:
            reqif_content = config_dict["reqif"]
            reqif_multiline_is_xhtml = reqif_content.get(
                "multiline_is_xhtml", False
            )
            reqif_enable_mid = reqif_content.get("enable_mid", False)
            reqif_import_markup = reqif_content.get("import_markup", None)

        return ProjectConfig(
            project_title=project_title,
            dir_for_sdoc_assets=dir_for_sdoc_assets,
            dir_for_sdoc_cache=dir_for_sdoc_cache,
            project_features=project_features,
            server_host=server_host,
            server_port=server_port,
            lazy_document_loading_threshold=lazy_document_loading_threshold,
            include_doc_paths=include_doc_paths,
            exclude_doc_paths=exclude_doc_paths,
            source_root_path=source_root_path,
            include_source_paths=include_source_paths,
            exclude_source_paths=exclude_source_paths,
            test_report_root_dict=test_report_root_dict,
            source_nodes=source_nodes,
            html2pdf_strict=html2pdf_strict,
            html2pdf_template=html2pdf_template,
            custom_css_path=custom_css_path,
            bundle_document_version=bundle_document_version,
            bundle_document_date=bundle_document_date,
            traceability_matrix_relation_columns=traceability_matrix_relation_columns,
            reqif_profile=reqif_profile,
            reqif_multiline_is_xhtml=reqif_multiline_is_xhtml,
            reqif_enable_mid=reqif_enable_mid,
            reqif_import_markup=reqif_import_markup,
            chromedriver=chromedriver,
            chrome_binary=chrome_binary,
            html2pdf_disable_ssl_check=html2pdf_disable_ssl_check,
            section_behavior=section_behavior,
            statistics_generator=statistics_generator,
            document_line_width=document_line_width,
            _config_last_update=config_last_update,
        )
