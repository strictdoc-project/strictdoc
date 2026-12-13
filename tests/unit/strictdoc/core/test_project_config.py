import os
import tempfile
import zipfile
from pathlib import Path

import pytest

from strictdoc.core.project_config import (
    DEPRECATED_FEATURES,
    OPT_IN_FEATURES,
    ProjectConfig,
    ProjectConfigLoader,
    ProjectFeature,
    SourceNodesEntry,
)
from strictdoc.features.html2pdf.html2pdf_format import HTML2PDFFormat
from strictdoc.formats.sdoc.sdoc_format import SDocFormat
from strictdoc.helpers.path_filter import PathFilter


def test_01_default_config() -> None:
    project_config = ProjectConfig.default_config()
    assert project_config.include_source_paths == []


#
# Project features.
#
def test_10__project_features__accepts_strings_or_enums() -> None:
    project_config = ProjectConfig(
        project_features=[
            ProjectFeature.DIFF,
            ProjectFeature.HTML2PDF.value,
            "REQIF",
        ]
    )
    assert project_config.is_activated_diff()
    assert project_config.is_activated_html2pdf()
    assert project_config.is_activated_reqif()


def test_11__project_features__all_features_excludes_deprecated_features() -> (
    None
):
    project_config = ProjectConfig(project_features=["ALL_FEATURES"])

    for feature_ in ProjectFeature.all():
        if feature_ in DEPRECATED_FEATURES or feature_ in OPT_IN_FEATURES:
            assert feature_ not in project_config.project_features
        else:
            assert feature_ in project_config.project_features


def test_12__project_features__all_features_keeps_explicit_deprecated_feature() -> (
    None
):
    project_config = ProjectConfig(
        project_features=["ALL_FEATURES", ProjectFeature.MATHJAX]
    )

    assert ProjectFeature.MATHJAX in project_config.project_features
    assert ProjectFeature.MERMAID not in project_config.project_features
    assert ProjectFeature.REQIF in project_config.project_features


def test_15__project_features__all_features_excludes_static_editing() -> None:
    project_config = ProjectConfig(project_features=["ALL_FEATURES"])

    assert ProjectFeature.STATIC_EDITING not in project_config.project_features
    assert project_config.get_feature("STATIC_EDITING") is None


def test_16__project_features__all_features_keeps_explicit_static_editing() -> None:
    project_config = ProjectConfig(
        project_features=["ALL_FEATURES", ProjectFeature.STATIC_EDITING]
    )

    assert ProjectFeature.STATIC_EDITING in project_config.project_features
    assert project_config.get_feature("STATIC_EDITING") is not None


def test_13__project_features__all_features_expands_via_constructor() -> None:
    project_config = ProjectConfig(project_features=["ALL_FEATURES", "SEARCH"])
    assert project_config.project_features == [
        feature_
        for feature_ in ProjectFeature.all()
        if feature_ not in DEPRECATED_FEATURES
        and feature_ not in OPT_IN_FEATURES
    ]


def test_14__project_features__all_features_expands_when_assigned_after_construction(
    tmp_path: Path,
) -> None:
    """
    Check that ALL_FEATURES expands when project_features is assigned.

    An extending create_config() commonly assigns project_features to an
    already-constructed ProjectConfig (`config.project_features = [...]`),
    bypassing the ALL_FEATURES expansion that __init__ would otherwise do.
    validate_and_finalize(), which every ProjectConfigLoader path calls,
    must still expand it.
    """
    config_path = tmp_path / "strictdoc_config.py"
    config_path.write_text(
        """\
from strictdoc.core.project_config import ProjectConfig

def create_config() -> ProjectConfig:
    config = ProjectConfig()
    config.project_features = ["ALL_FEATURES", "SEARCH"]
    return config
""",
        encoding="utf8",
    )

    project_config = ProjectConfigLoader.load(str(tmp_path))

    assert project_config.project_features == [
        feature_
        for feature_ in ProjectFeature.all()
        if feature_ not in DEPRECATED_FEATURES
        and feature_ not in OPT_IN_FEATURES
    ]


def test_30_include_doc_paths_bad_mask() -> None:
    with pytest.raises(
        ValueError, match="config: include_doc_paths: Path mask"
    ):
        _ = ProjectConfig(include_doc_paths=[" "])


def test_31_exclude_doc_paths_bad_mask() -> None:
    with pytest.raises(
        ValueError, match="config: exclude_doc_paths: Path mask"
    ):
        _ = ProjectConfig(exclude_doc_paths=[" "])


def test_32_include_source_paths_bad_mask() -> None:
    with pytest.raises(
        ValueError, match="config: include_source_paths: Path mask"
    ):
        _ = ProjectConfig(include_source_paths=[" "])


def test_33_exclude_source_paths_bad_mask() -> None:
    with pytest.raises(
        ValueError, match="config: exclude_source_paths: Path mask"
    ):
        _ = ProjectConfig(exclude_source_paths=[" "])


def test_34_exclude_paths_from_gitignore_tracked_separately(
    tmp_path: Path,
) -> None:
    (tmp_path / ".gitignore").write_text(
        "output/\n# a comment\n\nbuild/\n",
        encoding="utf8",
    )
    project_config = ProjectConfig(exclude_doc_paths=["/docs/drafts/"])
    project_config.input_paths = [str(tmp_path)]
    project_config.validate_and_finalize()

    assert project_config.exclude_paths_from_gitignore == [
        "/.git/",
        "output/",
        "build/",
    ]
    # The explicitly configured exclude is not mistaken for a gitignore one.
    assert "/docs/drafts/" not in project_config.exclude_paths_from_gitignore
    # Both still end up in the merged list used for actual filtering.
    assert project_config.exclude_doc_paths == [
        "/docs/drafts/",
        "/.git/",
        "output/",
        "build/",
    ]


#
# Editable document extensions.
#
def test_40_editable_document_extensions_only_sdoc() -> None:
    # SDocFormat is the base/always-available format, used here to test
    # the get_editable_document_extensions() mechanism itself (iterate
    # formats -> keep supports_edit() ones -> collect
    # supported_extensions()), independent of which formats a real
    # project happens to have configured.
    project_config = ProjectConfig(formats=[SDocFormat()])
    assert project_config.get_editable_document_extensions() == [".sdoc"]


def test_41_editable_document_extensions_excludes_non_editable_format() -> None:
    # HTML2PDFFormat is used (instead of a fake/stub Format) because it is
    # a real, permanently non-editable format: PDF output is exported
    # only, never edited through the UI, and supports_edit() is
    # guaranteed to stay False. This keeps the test meaningful without
    # inventing a throwaway Format subclass.
    project_config = ProjectConfig(formats=[SDocFormat(), HTML2PDFFormat()])
    extensions = project_config.get_editable_document_extensions()
    assert extensions == [".sdoc"]
    assert ".pdf" not in extensions


def test_60_valid_host_and_port() -> None:
    project_config = ProjectConfig(
        server_host="localhost123",
        server_port=5555,
    )
    assert project_config.server_host == "localhost123"
    assert project_config.server_port == 5555


def test_61_validate_invalid_host() -> None:
    with pytest.raises(AssertionError):
        _ = ProjectConfig(server_host="bad$host")


def test_62_validate_invalid_port() -> None:
    with pytest.raises(AssertionError):
        _ = ProjectConfig(server_port=1000000)


#
# draw.io editor.
#
def test_65_drawio_url_default_and_custom(tmp_path: Path) -> None:
    project_config = ProjectConfig(project_features=["DRAWIO"])
    assert project_config.get_drawio_url() == "https://embed.diagrams.net"
    # The diagram widget works only on the server.
    assert not project_config.is_activated_drawio()
    project_config.is_running_on_server = True
    assert project_config.is_activated_drawio()

    project_config = ProjectConfig(drawio_url="http://localhost:8080/")
    project_config.input_paths = [str(tmp_path)]
    project_config.validate_and_finalize()
    assert project_config.get_drawio_url() == "http://localhost:8080/"


def test_66_drawio_url_must_be_http_url(tmp_path: Path) -> None:
    project_config = ProjectConfig(drawio_url="localhost:8080")
    project_config.input_paths = [str(tmp_path)]
    with pytest.raises(ValueError, match="drawio_url"):
        project_config.validate_and_finalize()


def test_67_drawio_path_folder_or_archive(tmp_path: Path) -> None:
    (tmp_path / "drawio").mkdir()
    (tmp_path / "drawio" / "index.html").write_text("editor")
    with zipfile.ZipFile(tmp_path / "draw.war", "w") as archive:
        archive.writestr("index.html", "editor")

    for drawio_path_ in ("drawio", "draw.war"):
        project_config = ProjectConfig(drawio_path=drawio_path_)
        project_config.input_paths = [str(tmp_path)]
        project_config.validate_and_finalize()
        # A project-relative path becomes absolute.
        assert project_config.drawio_path == str(tmp_path / drawio_path_)
        # The StrictDoc server serves the local editor.
        assert project_config.get_drawio_url() == "/drawio/index.html"

    # The files of an editor folder inside the project are not documents or
    # source files of the project.
    project_config = ProjectConfig(drawio_path="drawio")
    project_config.input_paths = [str(tmp_path)]
    project_config.validate_and_finalize()
    assert "/drawio/" in project_config.exclude_doc_paths
    assert "/drawio/" in project_config.exclude_source_paths


def test_68_drawio_path_errors(tmp_path: Path) -> None:
    (tmp_path / "empty").mkdir()
    (tmp_path / "draw.war").write_text("not an archive")
    for options_, message_ in (
        ({"drawio_path": "empty"}, "has no index.html"),
        ({"drawio_path": "draw.war"}, "must be the draw.war file"),
        ({"drawio_path": "missing"}, "must be the draw.war file"),
        (
            {"drawio_path": "empty", "drawio_url": "https://example.com/"},
            "cannot be used together",
        ),
        (
            {"drawio_editor": "local", "drawio_url": "https://example.com/"},
            "cannot be used together",
        ),
        ({"drawio_editor": "offline"}, "must be one of online, local"),
    ):
        project_config = ProjectConfig(**options_)
        project_config.input_paths = [str(tmp_path)]
        with pytest.raises(ValueError, match=message_):
            project_config.validate_and_finalize()


def test_69_drawio_editor_local_without_path() -> None:
    project_config = ProjectConfig(drawio_editor="local")
    assert project_config.is_drawio_editor_local()
    assert project_config.get_drawio_url() == "/drawio/index.html"


#
# Config loading from Python files.
#
def test_70_load_python_config_with_canonical_filename() -> None:
    config_content = """\
from strictdoc.core.project_config import ProjectConfig

def create_config():
    return ProjectConfig(project_title="Canonical")
"""
    with tempfile.NamedTemporaryFile(
        suffix="_strictdoc_config.py", mode="w", delete=False
    ) as f:
        f.write(config_content)
        path = f.name
    try:
        config = ProjectConfigLoader.load_from_path_or_get_default(
            path_to_config=path
        )
        assert config.project_title == "Canonical"
    finally:
        Path(path).unlink()


def test_71_load_python_config_with_non_canonical_filename() -> None:
    config_content = """\
from strictdoc.core.project_config import ProjectConfig

def create_config():
    return ProjectConfig(project_title="NonCanonical")
"""
    with tempfile.NamedTemporaryFile(
        suffix="_my_custom_config.py", mode="w", delete=False
    ) as f:
        f.write(config_content)
        path = f.name
    try:
        config = ProjectConfigLoader.load_from_path_or_get_default(
            path_to_config=path
        )
        assert config.project_title == "NonCanonical"
    finally:
        Path(path).unlink()


def test_72_config_path_prefers_python_config_in_directory(
    tmp_path: Path,
) -> None:
    (tmp_path / "strictdoc_config.py").write_text(
        """\
from strictdoc.core.project_config import ProjectConfig

def create_config():
    return ProjectConfig(project_title="Python config")
"""
    )
    (tmp_path / "strictdoc.toml").write_text(
        '[project]\ntitle = "TOML config"\n'
    )

    config = ProjectConfigLoader.load_from_path_or_get_default(
        path_to_config=str(tmp_path)
    )

    assert config.project_title == "Python config"
    assert config.config_path == str(tmp_path / "strictdoc_config.py")


def test_73_config_path_points_to_toml_config_in_directory(
    tmp_path: Path,
) -> None:
    (tmp_path / "strictdoc.toml").write_text(
        '[project]\ntitle = "TOML config"\n'
    )

    config = ProjectConfigLoader.load_from_path_or_get_default(
        path_to_config=str(tmp_path)
    )

    assert config.project_title == "TOML config"
    assert config.config_path == str(tmp_path / "strictdoc.toml")


def test_74_config_path_without_config_file_in_directory(
    tmp_path: Path,
) -> None:
    config = ProjectConfigLoader.load_from_path_or_get_default(
        path_to_config=str(tmp_path)
    )

    assert config.project_title == ProjectConfig().project_title
    assert config.config_path is None


def test_80_lazy_document_loading_threshold_from_config(tmp_path: Path) -> None:
    path_to_config = tmp_path / "strictdoc_config.py"
    path_to_config.write_text(
        """\
from strictdoc.core.project_config import ProjectConfig


def create_config():
    return ProjectConfig(lazy_document_loading_threshold=50)
"""
    )
    project_config = ProjectConfigLoader.load_from_path_or_get_default(
        path_to_config=str(path_to_config)
    )
    assert project_config.lazy_document_loading_threshold == 50


def test_81_lazy_document_loading_threshold_default_when_absent(
    tmp_path: Path,
) -> None:
    path_to_config = tmp_path / "strictdoc_config.py"
    path_to_config.write_text(
        """\
from strictdoc.core.project_config import ProjectConfig


def create_config():
    return ProjectConfig(project_title="No threshold set")
"""
    )
    project_config = ProjectConfigLoader.load_from_path_or_get_default(
        path_to_config=str(path_to_config)
    )
    assert project_config.lazy_document_loading_threshold == 200


def test_90_gitignore_with_utf8_bom(tmp_path: Path) -> None:
    path_to_config = tmp_path / "strictdoc_config.py"
    path_to_config.write_text(
        """\
from strictdoc.core.project_config import ProjectConfig


def create_config():
    return ProjectConfig(project_title="Gitignore with BOM")
"""
    )
    # Some editors on Windows save files as UTF-8 with a BOM.
    (tmp_path / ".gitignore").write_bytes(b"\xef\xbb\xbf.conda-envs\nbuild/\n")

    project_config = ProjectConfigLoader.load_from_path_or_get_default(
        path_to_config=str(path_to_config)
    )
    project_config.input_paths = [str(tmp_path)]
    project_config.validate_and_finalize()

    assert ".conda-envs" in project_config.exclude_doc_paths
    assert "build/" in project_config.exclude_source_paths
    PathFilter(project_config.exclude_doc_paths, positive_or_negative=False)


def test_82_lazy_document_loading_threshold_zero_disables() -> None:
    project_config = ProjectConfig(lazy_document_loading_threshold=0)
    assert project_config.lazy_document_loading_threshold == 0


def test_83_lazy_document_loading_threshold_negative_rejected() -> None:
    with pytest.raises(AssertionError):
        _ = ProjectConfig(lazy_document_loading_threshold=-1)


def test_84_lazy_document_loading_compress_chunks_default_true() -> None:
    project_config = ProjectConfig()
    assert project_config.lazy_document_loading_compress_chunks is True


def test_85_lazy_document_loading_compress_chunks_disabled() -> None:
    project_config = ProjectConfig(lazy_document_loading_compress_chunks=False)
    assert project_config.lazy_document_loading_compress_chunks is False


def test_86_lazy_document_loading_compress_chunks_non_bool_rejected() -> None:
    with pytest.raises(AssertionError):
        _ = ProjectConfig(lazy_document_loading_compress_chunks=1)  # type: ignore[arg-type]


#
# Source nodes.
#
def test_90_relevant_source_nodes_entry_without_source_nodes() -> None:
    with tempfile.TemporaryDirectory() as tmp_dir:
        project_config = ProjectConfig.default_config()
        project_config.source_root_path = tmp_dir

        assert (
            project_config.get_relevant_source_nodes_entry(
                os.path.join(tmp_dir, "src", "file.c")
            )
            is None
        )
        assert (
            project_config.get_relevant_source_nodes_entry("src/file.c") is None
        )


def test_91_relevant_source_nodes_entry_with_source_nodes() -> None:
    with tempfile.TemporaryDirectory() as tmp_dir:
        source_nodes_entry = SourceNodesEntry(
            path="src", uid="SRC", node_type="REQUIREMENT"
        )
        project_config = ProjectConfig.default_config()
        project_config.source_root_path = tmp_dir
        project_config.source_nodes = [source_nodes_entry]

        assert (
            project_config.get_relevant_source_nodes_entry(
                os.path.join(tmp_dir, "src", "file.c")
            )
            is source_nodes_entry
        )
        assert (
            project_config.get_relevant_source_nodes_entry("src/file.c")
            is source_nodes_entry
        )
        assert (
            project_config.get_relevant_source_nodes_entry(
                os.path.join(tmp_dir, "tests", "file.c")
            )
            is None
        )
        assert (
            project_config.get_relevant_source_nodes_entry("tests/file.c")
            is None
        )
