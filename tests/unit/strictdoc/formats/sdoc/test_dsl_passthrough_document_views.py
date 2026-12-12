"""
@relation(SDOC-SRS-136, scope=file)
"""

from strictdoc.core.project_config import ProjectConfig
from strictdoc.formats.sdoc.models.document import SDocDocument
from strictdoc.formats.sdoc.reader import SDReader
from strictdoc.formats.sdoc.writer import SDWriter


def test_01_integrated_example(default_project_config: ProjectConfig) -> None:
    input_sdoc = """
[DOCUMENT]
TITLE: Test Doc
OPTIONS:
  VIEW_STYLE: Inline
  DEFAULT_VIEW: PRINT_VIEW
VIEWS:
- ID: PRINT_VIEW
  NAME: Print view
  TAGS:
  - OBJECT_TYPE: REQUIREMENT
    VISIBLE_FIELDS:
    - NAME: UID
      PLACEMENT: XYZ
    - NAME: STATEMENT
    - NAME: RATIONALE
- ID: SECOND_VIEW
  TAGS:
  - OBJECT_TYPE: REQUIREMENT
    VISIBLE_FIELDS:
    - NAME: TITLE
      PLACEMENT: ABC
    - NAME: STATEMENT
    - NAME: RATIONALE
  HIDDEN_TAGS:
  - SECOND_OBJ
""".lstrip()

    reader = SDReader()

    document = reader.read(input_sdoc)
    assert isinstance(document, SDocDocument)

    document: SDocDocument = reader.read(input_sdoc)

    writer = SDWriter(default_project_config)
    output = writer.write(document)

    assert input_sdoc == output


_INPUT_SDOC_WITH_FIRST_VIEW_HIDING_FIELDS = """
[DOCUMENT]
TITLE: Test Doc
VIEWS:
- ID: STATEMENT_ONLY
  TAGS:
  - OBJECT_TYPE: REQUIREMENT
    VISIBLE_FIELDS:
    - NAME: UID
    - NAME: STATEMENT
- ID: ALL_FIELDS
  TAGS:
  - OBJECT_TYPE: REQUIREMENT
    VISIBLE_FIELDS:
    - NAME: UID
    - NAME: TITLE
    - NAME: STATEMENT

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
    REQUIRED: False

[REQUIREMENT]
UID: REQ-1
TITLE: First requirement
STATEMENT: The widget shall be blue.
""".lstrip()


def test_02_writer_without_view_option_keeps_fields_hidden_by_first_view(
    default_project_config: ProjectConfig,
) -> None:
    """
    Check that the writer without a view option keeps the hidden fields.

    The writer is also used to save a document from the web UI. In that case,
    no view is selected, and the fields that the first view hides must stay in
    the .sdoc file.
    """

    assert default_project_config.view is None

    document = SDReader().read(_INPUT_SDOC_WITH_FIRST_VIEW_HIDING_FIELDS)
    assert isinstance(document, SDocDocument)

    output = SDWriter(default_project_config).write(document)

    assert (
        "[REQUIREMENT]\n"
        "UID: REQ-1\n"
        "TITLE: First requirement\n"
        "STATEMENT: The widget shall be blue.\n"
    ) in output


def test_03_writer_with_view_option_skips_fields_hidden_by_that_view(
    default_project_config: ProjectConfig,
) -> None:
    default_project_config.view = "STATEMENT_ONLY"

    document = SDReader().read(_INPUT_SDOC_WITH_FIRST_VIEW_HIDING_FIELDS)
    assert isinstance(document, SDocDocument)

    output = SDWriter(default_project_config).write(document)

    assert "UID: REQ-1\n" in output
    assert "STATEMENT: The widget shall be blue.\n" in output
    assert "TITLE: First requirement" not in output
