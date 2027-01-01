"""
@relation(SDOC-SRS-152, scope=file)
"""

from enum import Enum
from typing import List

import openpyxl
import xlrd

from strictdoc.helpers.auto_described import auto_described
from strictdoc.helpers.cast import assert_cast


class ExcelLibType(Enum):
    XLRD = 1
    OPENPYXL = 2


@auto_described
class ExcelSheetProxy:
    """
    An adapter class to open xls(xlrd) or xlsx(openpyxl) with the same interface.
    """

    def __init__(self, file: str) -> None:
        self.file = file
        if file.endswith(".xlsx"):
            self.workbook = openpyxl.load_workbook(file)
            self.sheet = self.workbook.active
            if self.sheet is None:  # pragma: no cover
                msg = "Couldn't open the first sheet of the workbook"
                raise RuntimeError(msg)
            self.lib = ExcelLibType.OPENPYXL
        elif file.endswith(".xls"):
            self.workbook = xlrd.open_workbook(file, on_demand=True)
            self.sheet = self.workbook.sheet_by_index(0)
            self.lib = ExcelLibType.XLRD
        else:  # pragma: no cover
            msg = "Unsupported file format"
            raise AssertionError(msg)

    @property
    def name(self) -> str:
        """
        Returns the name of the first sheet.
        """
        if self.lib == ExcelLibType.OPENPYXL:
            return str(self.sheet.title)
        if self.lib == ExcelLibType.XLRD:
            return str(self.sheet.name)
        raise AssertionError

    @property
    def ncols(self) -> int:
        """
        The number of columns.
        """
        if self.lib == ExcelLibType.OPENPYXL:
            return assert_cast(self.sheet.max_column, int)
        if self.lib == ExcelLibType.XLRD:
            return assert_cast(self.sheet.ncols, int)
        raise AssertionError

    @property
    def nrows(self) -> int:
        """
        The number of rows.
        """
        if self.lib == ExcelLibType.OPENPYXL:
            return assert_cast(self.sheet.max_row, int)
        if self.lib == ExcelLibType.XLRD:
            return assert_cast(self.sheet.nrows, int)
        raise AssertionError

    def row_values(self, row: int) -> List[str]:
        """
        Return a full row as a list of strings.
        """
        if self.lib == ExcelLibType.OPENPYXL:
            return [
                ExcelSheetProxy._to_string(cell.value)
                for cell in self.sheet[row + 1]
            ]
        if self.lib == ExcelLibType.XLRD:
            return [
                ExcelSheetProxy._to_string(value)
                for value in self.sheet.row_values(row)
            ]
        raise AssertionError

    @staticmethod
    def _to_string(value: object) -> str:
        if value is None:
            return ""
        # xlrd reads every number as a float, so 1 would become "1.0".
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value)
