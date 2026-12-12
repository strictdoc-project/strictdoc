"""
@relation(SDOC-SRS-136, scope=file)
"""

from strictdoc.core.project_config import ProjectConfig
from strictdoc.formats.sdoc.models.document import SDocDocument
from strictdoc.formats.sdoc.reader import SDReader
from strictdoc.formats.sdoc.writer import SDWriter


def test_001_minimal_doc(default_project_config: ProjectConfig) -> None:
    input_sdoc = """
[DOCUMENT]
TITLE: Fragment

[GRAMMAR]
IMPORT_FROM_FILE: grammar.sgra

[[SECTION]]
TITLE: First section

[[/SECTION]]
""".lstrip()

    reader = SDReader()

    document = reader.read(input_sdoc)
    assert isinstance(document, SDocDocument)

    writer = SDWriter(default_project_config)
    output = writer.write(document)

    assert input_sdoc == output
