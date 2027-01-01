from pathlib import Path

import openpyxl

from strictdoc.formats.excel.import_.excel_to_sdoc_converter import (
    ExcelToSDocConverter,
)
from strictdoc.formats.sdoc.models.node import SDocNode


def _field(node: SDocNode, name: str) -> str:
    return node.ordered_fields_lookup[name][0].get_text_value()


def test_01_numeric_cells_are_imported_as_text(tmp_path: Path) -> None:
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.append(["ID", "Title", "Statement", "Parent", 2026])
    sheet.append([0, 2.5, 100, None, 0])
    sheet.append([1, "Second", "The system shall work.", 0, None])
    excel_file = str(tmp_path / "input.xlsx")
    workbook.save(excel_file)

    document = ExcelToSDocConverter.convert(excel_file)

    first, second = document.section_contents
    assert _field(first, "UID") == "0"
    assert _field(first, "TITLE") == "2.5"
    assert _field(first, "STATEMENT") == "100\n"
    assert _field(first, "2026") == "0"
    assert _field(second, "UID") == "1"
    assert second.relations[0].ref_uid == "0"
