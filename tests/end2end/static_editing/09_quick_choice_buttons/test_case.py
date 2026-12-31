"""
@relation(SDOC-SRS-216, scope=file)
"""

import os

from tests.end2end.e2e_case import E2ECase
from tests.end2end.exporter import SDocTestHTMLExporter

path_to_this_test_file_folder = os.path.dirname(os.path.abspath(__file__))

SELECTOR_CHANGE_COUNT = '[data-testid="static-editing-change-count"]'
SELECTOR_PREVIEW = '[data-testid="static-editing-preview"]'


def _quick_choice(field: str, option: str) -> str:
    return f'[data-testid="node-quick-choice-{field}-{option}"]'


def _get_export(test_case: E2ECase) -> dict:
    return test_case.execute_async_script(
        "const done = arguments[arguments.length - 1];"
        "window.StrictDoc.staticEditing.getExport().then(done);"
    )


class Test(E2ECase):
    def test(self) -> None:
        with SDocTestHTMLExporter(
            input_path=path_to_this_test_file_folder
        ) as exporter:
            self.open(
                exporter.get_output_path_as_uri()
                + "09_quick_choice_buttons/input/input.sdoc.html"
            )
            self.assert_text("System X shall do Y.")

            # A SingleChoice field with few options shows a button for each
            # option except the current value. A field with more options
            # shows no buttons.
            self.assert_element(_quick_choice("STATUS", "Active"))
            self.assert_element(_quick_choice("STATUS", "Obsolete"))
            self.assert_element_not_present(_quick_choice("STATUS", "Draft"))
            self.assert_element_not_present(_quick_choice("PRIORITY", "P2"))

            # A click stores the change like the edit form.
            self.click(_quick_choice("STATUS", "Active"))
            self.assert_text("1 local change", SELECTOR_CHANGE_COUNT)
            self.assert_text(
                "Changed locally, not yet applied:", SELECTOR_PREVIEW
            )
            self.assert_text("Active", SELECTOR_PREVIEW)
            assert _get_export(self)["changes"][0]["fields"] == [
                {
                    "name": "STATUS",
                    "index": 0,
                    "old_value": "Draft",
                    "new_value": "Active",
                },
            ]

            # The buttons follow the changed value.
            self.assert_element(_quick_choice("STATUS", "Draft"))
            self.assert_element(_quick_choice("STATUS", "Obsolete"))
            self.assert_element_not_present(_quick_choice("STATUS", "Active"))

            # The edit form shows the changed value, and a change in the form
            # stays when a button changes another field.
            self.hover('[data-testid="node-requirement"]')
            self.click('[data-testid="node-static-edit-action"]')
            assert (
                self.get_value('select[data-testid="form-field-STATUS"]')
                == "Active"
            )
            self.update_text(
                '[data-testid="form-field-STATEMENT"]', "System X shall do Z."
            )
            self.click('[data-testid="form-submit-action"]')
            self.click(_quick_choice("STATUS", "Obsolete"))
            assert _get_export(self)["changes"][0]["fields"] == [
                {
                    "name": "STATUS",
                    "index": 0,
                    "old_value": "Draft",
                    "new_value": "Obsolete",
                },
                {
                    "name": "STATEMENT",
                    "index": 0,
                    "old_value": "System X shall do Y.",
                    "new_value": "System X shall do Z.",
                },
            ]

            # The change survives a page reload.
            self.refresh()
            self.assert_text("1 local change", SELECTOR_CHANGE_COUNT)
            self.assert_element(_quick_choice("STATUS", "Draft"))
            self.assert_element_not_present(_quick_choice("STATUS", "Obsolete"))

            # Selecting the source value again removes the field change.
            self.click(_quick_choice("STATUS", "Draft"))
            assert _get_export(self)["changes"][0]["fields"] == [
                {
                    "name": "STATEMENT",
                    "index": 0,
                    "old_value": "System X shall do Y.",
                    "new_value": "System X shall do Z.",
                },
            ]

            # A node marked for deletion shows no buttons.
            self.hover('[data-testid="node-requirement"]')
            self.click('[data-testid="node-static-delete-action"]')
            self.assert_text("Marked for deletion", SELECTOR_PREVIEW)
            self.assert_element_not_present(_quick_choice("STATUS", "Active"))
