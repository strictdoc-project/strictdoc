"""
@relation(SDOC-SRS-28, scope=file)
"""

from pathlib import Path
from typing import Dict, List

import pytest

from strictdoc.core.project_config import (
    ProjectConfig,
    ProjectFeature,
    SourceNodesEntry,
)
from strictdoc.core.traceability_index import TraceabilityIndex
from strictdoc.core.traceability_index_builder import TraceabilityIndexBuilder
from strictdoc.core.validation_error import (
    MultipleValidationErrorAsList,
)
from strictdoc.features.document.commands.delete_requirement import (
    DeleteRequirementCommand,
)
from strictdoc.formats.sdoc.models.document import SDocDocument
from strictdoc.helpers.parallelizer import NullParallelizer

# The default grammar has no Child relation.
GRAMMAR = """\
[GRAMMAR]
ELEMENTS:
- TAG: REQUIREMENT
  FIELDS:
  - TITLE: UID
    TYPE: String
    REQUIRED: True
  - TITLE: STATEMENT
    TYPE: String
    REQUIRED: True
  RELATIONS:
  - TYPE: Parent
  - TYPE: Child
  - TYPE: File
"""

# Each error message starts with "Cannot remove node '<UID>'" or with "Cannot
# remove document '<UID>'". The rest depends on the reference.
REASONS = {
    "Parent": "with incoming relations from:\n'{declared_in}'.",
    "Child": "with incoming relations from:\n'{declared_in}'.",
    "LINK": "with incoming LINKs from: '{declared_in}' -> '{target}'.",
    "@relation": "with incoming @relation markers from: {declared_in}.",
    "DOCUMENT_FROM_FILE": "because it is included in document '{declared_in}'.",
    "source_nodes": (
        "because the source_nodes option in {declared_in} names it."
    ),
}


def _create_project(
    tmp_path: Path, declared_in: str, reference: str, target: str
) -> ProjectConfig:
    """
    Create a project with the given reference.

    The project has these files:

    - a.sdoc: document DOC-A with the section SECTION-A. The section holds the
      nodes A-1 and A-2 and the included document DOC-F. The node A-2 has the
      anchor ANCHOR-A.
    - b.sdoc: document DOC-B with the node B-1 and its parent B-2. The
      source_nodes option names DOC-B.
    - f.sdoc: document DOC-F with the node F-1.
    - module.py: a source file.
    """

    def create_document(name: str, content: str) -> str:
        metadata = ""
        if declared_in == f"DOC-{name}" and reference == "LINK":
            metadata = f"METADATA:\n  NOTE: [LINK: {target}]\n"
        return (
            f"[DOCUMENT]\nTITLE: DOC-{name}\nUID: DOC-{name}\n{metadata}\n"
            f"{GRAMMAR}\n{content}"
        )

    def create_node(
        uid: str, statement: str = "Statement.", relations: str = ""
    ) -> str:
        if uid == declared_in and reference == "LINK":
            # An error message lists the node once, also for two LINKs.
            statement = f"See [LINK: {target}] and [LINK: {target}]."
        elif uid == declared_in:
            key = "PATH" if reference == "File" else "VALUE"
            relations += f"- TYPE: {reference}\n  {key}: {target}\n"
        if len(relations) > 0:
            relations = f"RELATIONS:\n{relations}"
        return (
            f"[REQUIREMENT]\nUID: {uid}\nSTATEMENT: >>>\n{statement}\n<<<\n"
            f"{relations}\n"
        )

    section_content = (
        create_node("A-1")
        + create_node("A-2", statement="[ANCHOR: ANCHOR-A]")
        + "[DOCUMENT_FROM_FILE]\nFILE: f.sdoc\n"
    )
    marker = f"@relation({target}, scope=file)"
    files: Dict[str, str] = {
        "a.sdoc": create_document(
            "A",
            "[[SECTION]]\nUID: SECTION-A\nTITLE: Section A\n\n"
            f"{section_content}\n[[/SECTION]]\n",
        ),
        "b.sdoc": create_document(
            "B",
            create_node("B-1", relations="- TYPE: Parent\n  VALUE: B-2\n")
            + create_node("B-2"),
        ),
        "f.sdoc": create_document("F", create_node("F-1")),
        "module.py": (
            f'"""\n{marker if declared_in == "module.py" else "Text."}\n"""\n'
        ),
    }
    input_path = tmp_path / "input"
    input_path.mkdir()
    for file_name_, content_ in files.items():
        (input_path / file_name_).write_text(content_, encoding="utf8")

    return ProjectConfig(
        input_paths=[str(input_path)],
        source_root_path=str(input_path),
        dir_for_sdoc_cache=str(tmp_path / "cache"),
        project_features=[ProjectFeature.REQUIREMENT_TO_SOURCE_TRACEABILITY],
        source_nodes=[
            SourceNodesEntry(path="src/", uid="DOC-B", node_type="REQUIREMENT")
        ],
    )


def _build_traceability_index(
    project_config: ProjectConfig,
) -> TraceabilityIndex:
    return TraceabilityIndexBuilder.create(
        project_config=project_config,
        parallelizer=NullParallelizer(),
        skip_source_files=False,
    )


def _get_validation_errors(
    traceability_index: TraceabilityIndex,
    project_config: ProjectConfig,
    removed: str,
) -> List[str]:
    node = traceability_index.get_node_by_uid(removed)
    try:
        if isinstance(node, SDocDocument):
            traceability_index.validate_can_remove_document(
                node, project_config
            )
        else:
            DeleteRequirementCommand(
                requirement=node, traceability_index=traceability_index
            ).validate()
    except MultipleValidationErrorAsList as exception_:
        return exception_.errors
    return []


@pytest.mark.parametrize(
    ("declared_in", "reference", "target", "removed", "blocked"),
    [
        ("A-1", "Parent", "A-2", "DOC-A", False),
        ("A-1", "Parent", "A-2", "A-1", False),
        ("A-1", "Parent", "A-2", "A-2", True),
        ("A-2", "Parent", "A-1", "SECTION-A", False),
        ("A-1", "Parent", "B-1", "DOC-A", False),
        ("A-1", "Parent", "B-1", "A-1", False),
        ("B-1", "Parent", "A-1", "DOC-A", True),
        ("B-1", "Parent", "A-1", "A-1", True),
        ("A-1", "Child", "B-1", "DOC-A", False),
        ("A-1", "Child", "B-1", "A-1", False),
        ("B-1", "Child", "A-1", "DOC-A", True),
        ("B-1", "Child", "A-1", "A-1", True),
        ("A-1", "LINK", "A-2", "DOC-A", False),
        ("A-1", "LINK", "ANCHOR-A", "DOC-A", False),
        ("A-1", "LINK", "DOC-A", "DOC-A", False),
        ("A-2", "LINK", "A-1", "SECTION-A", False),
        ("B-1", "LINK", "A-1", "DOC-A", True),
        ("B-1", "LINK", "ANCHOR-A", "DOC-A", True),
        ("B-1", "LINK", "ANCHOR-A", "SECTION-A", True),
        ("B-1", "LINK", "DOC-A", "DOC-A", True),
        # The METADATA of a document has the LINK.
        ("DOC-A", "LINK", "A-1", "DOC-A", False),
        ("DOC-B", "LINK", "A-1", "DOC-A", True),
        ("module.py", "@relation", "A-1", "DOC-A", True),
        ("module.py", "@relation", "A-1", "A-1", True),
        # The File relation leaves the project together with A-1.
        ("A-1", "File", "module.py", "DOC-A", False),
        ("A-1", "File", "module.py", "A-1", False),
        # SECTION-A includes DOC-F. The file f.sdoc stays on disk.
        ("F-1", "Parent", "A-1", "DOC-A", True),
        ("F-1", "Parent", "A-1", "SECTION-A", True),
        ("B-1", "Parent", "F-1", "DOC-A", False),
        ("B-1", "Parent", "F-1", "SECTION-A", False),
        # Every project has these two references.
        ("DOC-A", "DOCUMENT_FROM_FILE", "DOC-F", "DOC-F", True),
        ("strictdoc_config.py", "source_nodes", "DOC-B", "DOC-B", True),
    ],
)
def test_deletion_with_one_reference(
    declared_in: str,
    reference: str,
    target: str,
    removed: str,
    blocked: bool,
    tmp_path: Path,
) -> None:
    project_config = _create_project(tmp_path, declared_in, reference, target)
    traceability_index = _build_traceability_index(project_config)

    errors = _get_validation_errors(traceability_index, project_config, removed)

    if blocked:
        kind = "document" if target.startswith("DOC-") else "node"
        reason = REASONS[reference].format(
            declared_in=declared_in, target=target
        )
        assert errors == [f"Cannot remove {kind} '{target}' {reason}"]
    else:
        assert errors == []


def test_source_nodes_without_source_traceability(tmp_path: Path) -> None:
    project_config = _create_project(
        tmp_path, "strictdoc_config.py", "source_nodes", "DOC-B"
    )
    # Without this feature, the build does not read source_nodes.
    project_config.project_features = []
    traceability_index = _build_traceability_index(project_config)

    errors = _get_validation_errors(traceability_index, project_config, "DOC-B")

    assert errors == []


def test_error_lists_node_of_cycle_once(tmp_path: Path) -> None:
    project_config = _create_project(tmp_path, "B-1", "Parent", "A-1")
    traceability_index = _build_traceability_index(project_config)
    # A build rejects each cycle. This function accepts a cycle if the
    # relation has a role.
    traceability_index.update_requirement_parent_uid(
        traceability_index.get_node_by_uid("A-1"),
        parent_uid="B-1",
        role="Refines",
    )

    errors = _get_validation_errors(traceability_index, project_config, "A-1")

    assert errors == [
        "Cannot remove node 'A-1' with incoming relations from:\n'B-1'."
    ]
