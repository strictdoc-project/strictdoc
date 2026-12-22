"""
@relation(SDOC-SRS-162, scope=file)
"""

from pathlib import Path
from typing import Dict, List, Tuple

import pytest

from strictdoc.core.project_config import (
    ProjectConfig,
    ProjectFeature,
    SourceNodesEntry,
)
from strictdoc.core.traceability_index import TraceabilityIndex
from strictdoc.core.traceability_index_builder import TraceabilityIndexBuilder
from strictdoc.features.document.commands.delete_requirement import (
    DeleteRequirementCommand,
)
from strictdoc.formats.sdoc.writer import SDWriter
from strictdoc.helpers.parallelizer import NullParallelizer

GRAMMAR = """\
[GRAMMAR]
ELEMENTS:
- TAG: REQUIREMENT
  FIELDS:
  - TITLE: UID
    TYPE: String
    REQUIRED: False
  - TITLE: TITLE
    TYPE: String
    REQUIRED: False
  - TITLE: STATEMENT
    TYPE: String
    REQUIRED: True
  RELATIONS:
  - TYPE: Parent
  - TYPE: Parent
    ROLE: Refines
  - TYPE: Child
  - TYPE: Child
    ROLE: Refines
"""


@pytest.fixture(autouse=True)
def skip_validation(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Skip the validation.

    The validation blocks the deletion of a node with a child node. These tests
    cover the deletion.
    """
    monkeypatch.setattr(DeleteRequirementCommand, "validate", lambda _: None)


def _create_document(name: str, content: str) -> str:
    return (
        f"[DOCUMENT]\nTITLE: Document {name}\nUID: DOC-{name}\n\n"
        f"{GRAMMAR}\n{content}"
    )


def _create_section(uid: str, content: str) -> str:
    return (
        f"[[SECTION]]\nUID: {uid}\nTITLE: Section\n\n{content}[[/SECTION]]\n\n"
    )


def _create_node(
    name: str, statement: str = "Statement.", relations: str = ""
) -> str:
    # StrictDoc finds LINKs only in multiline fields.
    return (
        f"[REQUIREMENT]\n{name}\nSTATEMENT: >>>\n{statement}\n<<<\n"
        f"{relations}\n"
    )


def _create_project(tmp_path: Path, files: Dict[str, str]) -> ProjectConfig:
    input_path = tmp_path / "input"
    input_path.mkdir()
    for file_name_, content_ in files.items():
        (input_path / file_name_).write_text(content_, encoding="utf8")
    return ProjectConfig(
        input_paths=[str(input_path)],
        source_root_path=str(input_path),
        dir_for_sdoc_cache=str(tmp_path / "cache"),
        project_features=[ProjectFeature.REQUIREMENT_TO_SOURCE_TRACEABILITY],
    )


def _build_traceability_index(
    project_config: ProjectConfig,
) -> TraceabilityIndex:
    return TraceabilityIndexBuilder.create(
        project_config=project_config,
        parallelizer=NullParallelizer(),
        skip_source_files=False,
    )


def _delete_node(
    traceability_index: TraceabilityIndex,
    project_config: ProjectConfig,
    node_uid: str,
) -> None:
    """
    Delete a node and write the document to disk, like the web server.
    """
    node = traceability_index.get_node_by_uid(node_uid)
    document = node.get_document()
    DeleteRequirementCommand(
        requirement=node, traceability_index=traceability_index
    ).perform()
    SDWriter(project_config).write_to_file(document)


def _get_links(
    traceability_index: TraceabilityIndex,
) -> List[Tuple[str, str, str, str]]:
    """
    Return the parents, the children and the incoming LINKs of all nodes.
    """
    links: List[Tuple[str, str, str, str]] = []
    for document_ in traceability_index.document_tree.document_list:
        document_iterator = traceability_index.get_document_iterator(document_)
        for node_, _ in document_iterator.all_content():
            title = node_.get_display_title()
            links.extend(
                (title, "parent", parent_.get_display_title(), str(role_))
                for parent_, role_ in (
                    traceability_index.get_parent_relations_with_roles(node_)
                )
            )
            links.extend(
                (title, "child", child_.get_display_title(), str(role_))
                for child_, role_ in (
                    traceability_index.get_child_relations_with_roles(node_)
                )
            )
            links.extend(
                (title, "LINK", link_.parent_node().get_display_title(), "")
                for link_ in traceability_index.get_incoming_links(node_) or []
            )
    return sorted(links)


@pytest.mark.parametrize("deleted_node", ["A-1", "SECTION-A"])
def test_links_after_deletion_match_new_build(
    deleted_node: str, tmp_path: Path
) -> None:
    node_with_links = _create_node(
        "UID: A-1",
        "See [LINK: B-1] and [LINK: B-1].",
        "RELATIONS:\n"
        "- TYPE: Parent\n  VALUE: B-1\n"
        "- TYPE: Child\n  VALUE: B-2\n"
        "- TYPE: Parent\n  VALUE: B-3\n  ROLE: Refines\n"
        "- TYPE: Child\n  VALUE: B-4\n  ROLE: Refines\n",
    )
    project_config = _create_project(
        tmp_path,
        {
            "a.sdoc": _create_document(
                "A",
                _create_section(
                    "SECTION-A",
                    node_with_links
                    + _create_node("TITLE: No UID", "See [LINK: B-1].")
                    + "[DOCUMENT_FROM_FILE]\nFILE: f.sdoc\n\n",
                ),
            ),
            "b.sdoc": _create_document(
                "B", "".join(_create_node(f"UID: B-{i_}") for i_ in range(1, 5))
            ),
            # SECTION-A includes this document. The deletion of SECTION-A does
            # not delete the included file. As a result, the links of F-1 stay.
            "f.sdoc": _create_document(
                "F",
                _create_node(
                    "UID: F-1",
                    "See [LINK: B-2].",
                    "RELATIONS:\n- TYPE: Parent\n  VALUE: B-1\n",
                ),
            ),
        },
    )
    traceability_index = _build_traceability_index(project_config)

    _delete_node(traceability_index, project_config, deleted_node)

    assert _get_links(traceability_index) == _get_links(
        _build_traceability_index(project_config)
    )


def test_deletion_of_node_merged_with_source_code(tmp_path: Path) -> None:
    project_config = _create_project(
        tmp_path,
        {
            "a.sdoc": _create_document(
                "A",
                _create_section("SECTION-A", _create_node("UID: A-1"))
                + _create_node("UID: A-2"),
            ),
            # The comment replaces the statement of A-1. The graph has no entry
            # for the LINK in the comment.
            "test.cpp": (
                "/**\n * UID: A-1\n *\n * STATEMENT: See [LINK: A-2].\n */\n"
                "TEST(Suite, Test) {}\n"
            ),
            # The test result is a child node of A-1. The link from A-1 to the
            # test result and the link back have different roles.
            "report.gtest.junit.xml": (
                '<testsuite name="Suite" tests="1" failures="0">\n'
                '<testcase classname="Suite" name="Test" time="0"/>\n'
                "</testsuite>\n"
            ),
        },
    )
    project_config.source_nodes = [
        SourceNodesEntry(path=".", uid="DOC-A", node_type="REQUIREMENT")
    ]
    traceability_index = _build_traceability_index(project_config)
    test_result = traceability_index.get_node_by_uid("Suite.Test")
    assert len(traceability_index.get_parent_requirements(test_result)) == 1

    _delete_node(traceability_index, project_config, "SECTION-A")

    assert traceability_index.get_parent_requirements(test_result) == []
    # The page of test.cpp shows A-1 until the next build.
    assert traceability_index.get_linkable_node_by_uid_weak("A-1") is not None
