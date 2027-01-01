import os
from collections.abc import Callable
from pathlib import Path
from unittest import mock

import pytest

from strictdoc.core.project_config import ProjectConfig
from strictdoc.formats.markdown.grammar_reader import MarkdownGrammarReader
from strictdoc.formats.markdown.reader import SDMarkdownReader
from strictdoc.formats.sdoc.grammar_reader import SDocGrammarReader
from strictdoc.formats.sdoc.models.document import SDocDocument
from strictdoc.formats.sdoc.models.document_grammar import DocumentGrammar
from strictdoc.formats.sdoc.pickle_cache import FileState, PickleCache
from strictdoc.formats.sdoc.reader import SDReader
from strictdoc.formats.sdoc_source_code.caching_reader import (
    SourceFileTraceabilityCachingReader,
)
from strictdoc.formats.sdoc_source_code.models.source_file_info import (
    SourceFileTraceabilityInfo,
)
from strictdoc.formats.sdoc_source_code.reader import (
    SourceFileTraceabilityReader,
)
from strictdoc.helpers.md5 import get_file_md5


def create_project_config(tmp_path: Path) -> ProjectConfig:
    project_config = ProjectConfig.default_config()
    project_config.output_dir = str(tmp_path / "output")
    project_config.dir_for_sdoc_cache = str(tmp_path / "cache")
    return project_config


def test_01_cache_miss_when_no_cache_file_exists(tmp_path: Path) -> None:
    project_config = create_project_config(tmp_path)
    input_file = tmp_path / "document.sdoc"
    input_file.write_text("content")

    assert (
        PickleCache.read_from_cache(str(input_file), project_config, "sdoc")
        is None
    )


def test_02_cache_hit_reuses_content_and_does_not_rehash_when_unchanged(
    tmp_path: Path,
) -> None:
    project_config = create_project_config(tmp_path)
    input_file = tmp_path / "document.sdoc"
    input_file.write_text("content")

    PickleCache.save_to_cache(
        "parsed-content",
        str(input_file),
        project_config,
        "sdoc",
        PickleCache.get_file_state(str(input_file)),
    )

    with mock.patch(
        "strictdoc.formats.sdoc.pickle_cache.get_file_md5"
    ) as get_file_md5_mock:
        result = PickleCache.read_from_cache(
            str(input_file), project_config, "sdoc"
        )

    assert result == "parsed-content"
    # The fast (stat-only) path must not need to hash the file's content.
    get_file_md5_mock.assert_not_called()


def test_03_cache_miss_when_file_content_changes(tmp_path: Path) -> None:
    project_config = create_project_config(tmp_path)
    input_file = tmp_path / "document.sdoc"
    input_file.write_text("content")

    PickleCache.save_to_cache(
        "parsed-content",
        str(input_file),
        project_config,
        "sdoc",
        PickleCache.get_file_state(str(input_file)),
    )

    input_file.write_text("different content, different size")

    assert (
        PickleCache.read_from_cache(str(input_file), project_config, "sdoc")
        is None
    )


def test_04_cache_hit_via_content_hash_when_mtime_changes_but_content_does_not(
    tmp_path: Path,
) -> None:
    project_config = create_project_config(tmp_path)
    input_file = tmp_path / "document.sdoc"
    input_file.write_text("content")

    PickleCache.save_to_cache(
        "parsed-content",
        str(input_file),
        project_config,
        "sdoc",
        PickleCache.get_file_state(str(input_file)),
    )

    # Simulate a git checkout: mtime changes, content and size do not.
    future_time = Path(input_file).stat().st_mtime + 3600
    os.utime(input_file, (future_time, future_time))

    with mock.patch(
        "strictdoc.formats.sdoc.pickle_cache.get_file_md5",
        wraps=get_file_md5,
    ) as get_file_md5_mock:
        result = PickleCache.read_from_cache(
            str(input_file), project_config, "sdoc"
        )
        assert result == "parsed-content"
        # The mtime mismatch forces exactly one content-hash fallback check.
        get_file_md5_mock.assert_called_once()

    # The entry is healed after the content-hash fallback, so a subsequent
    # read hits the fast (stat-only) path again.
    with mock.patch(
        "strictdoc.formats.sdoc.pickle_cache.get_file_md5"
    ) as get_file_md5_mock:
        result = PickleCache.read_from_cache(
            str(input_file), project_config, "sdoc"
        )
        assert result == "parsed-content"
        get_file_md5_mock.assert_not_called()


def test_05_cache_skips_save_when_file_changes_before_read(
    tmp_path: Path,
) -> None:
    project_config: ProjectConfig = create_project_config(tmp_path)
    input_file: Path = tmp_path / "document.sdoc"
    input_file.write_bytes(b"A")
    file_state: FileState = PickleCache.get_file_state(str(input_file))

    # The new content has the same size, and a coarse file system timestamp
    # can also give it the same mtime.
    input_file.write_bytes(b"B")
    os.utime(input_file, ns=(file_state.mtime_ns, file_state.mtime_ns))
    PickleCache.save_to_cache(
        "B", str(input_file), project_config, "sdoc", file_state
    )
    assert (
        PickleCache.read_from_cache(str(input_file), project_config, "sdoc")
        is None
    )

    # The file goes back to the content that the state was taken from.
    input_file.write_bytes(b"A")
    os.utime(input_file, ns=(file_state.mtime_ns, file_state.mtime_ns))
    assert (
        PickleCache.read_from_cache(str(input_file), project_config, "sdoc")
        is None
    )


@pytest.mark.parametrize(
    (
        "file_name",
        "content_template",
        "read_from_file",
        "parser",
        "parse_method_name",
    ),
    [
        pytest.param(
            "document.sdoc",
            "[DOCUMENT]\nTITLE: {version}\n",
            SDReader().read_from_file,
            SDReader,
            "read_with_parse_context",
            id="sdoc",
        ),
        pytest.param(
            "grammar.sgra",
            "[GRAMMAR]\nELEMENTS:\n- TAG: {version}\n"
            "  FIELDS:\n  - TITLE: STATEMENT\n    TYPE: String\n"
            "    REQUIRED: True\n",
            SDocGrammarReader().read_from_file,
            SDocGrammarReader,
            "read",
            id="sdoc-grammar",
        ),
        pytest.param(
            "document.md",
            "# {version}\n",
            SDMarkdownReader().read_from_file,
            SDMarkdownReader,
            "read",
            id="markdown",
        ),
        pytest.param(
            "grammar.md",
            "# Grammar\n\n## Element: {version}\n\n### Field: STATEMENT\n\n"
            "**Type**: String\n**Required**: True\n",
            MarkdownGrammarReader().read_from_file,
            MarkdownGrammarReader,
            "read",
            id="markdown-grammar",
        ),
        pytest.param(
            "source.txt",
            "# @relation({version}, scope=file)\n",
            SourceFileTraceabilityCachingReader.read_from_file,
            SourceFileTraceabilityReader,
            "read",
            id="source-code",
        ),
    ],
)
def test_06_next_read_uses_file_saved_during_parse(
    tmp_path: Path,
    file_name: str,
    content_template: str,
    read_from_file: Callable[[str, ProjectConfig], object],
    parser: type,
    parse_method_name: str,
) -> None:
    project_config: ProjectConfig = create_project_config(tmp_path)
    input_file: Path = tmp_path / file_name
    file_path: str = str(input_file)
    input_file.write_text(
        content_template.format(version="FIRST"), encoding="utf-8"
    )
    original_time: float = input_file.stat().st_mtime - 3600
    os.utime(input_file, (original_time, original_time))
    parse: Callable[..., object] = getattr(parser, parse_method_name)

    def parse_after_rewrite(*args: object, **kwargs: object) -> object:
        input_file.write_text(
            content_template.format(version="FINAL"), encoding="utf-8"
        )
        return parse(*args, **kwargs)

    with mock.patch.object(
        parser,
        parse_method_name,
        autospec=True,
        side_effect=parse_after_rewrite,
    ) as parse_mock:
        first_result: object = read_from_file(file_path, project_config)
        parse_mock.assert_called_once()

    assert _get_parsed_version(first_result) == "FIRST"
    final_result: object = read_from_file(file_path, project_config)
    assert _get_parsed_version(final_result) == "FINAL"


def _get_parsed_version(parsed_content: object) -> str:
    if isinstance(parsed_content, SDocDocument):
        return parsed_content.title
    if isinstance(parsed_content, DocumentGrammar):
        return parsed_content.elements[0].tag
    assert isinstance(parsed_content, SourceFileTraceabilityInfo)
    (requirement_uid,) = parsed_content.ng_map_reqs_to_markers
    return requirement_uid
