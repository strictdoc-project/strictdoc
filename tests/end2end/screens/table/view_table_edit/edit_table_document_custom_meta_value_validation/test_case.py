from selenium.webdriver.common.keys import Keys

from tests.end2end.e2e_case import E2ECase
from tests.end2end.end2end_test_setup import End2EndTestSetup
from tests.end2end.helpers.components.viewtype_selector import ViewType_Selector
from tests.end2end.helpers.screens.project_index.screen_project_index import (
    Screen_ProjectIndex,
)
from tests.end2end.server import SDocTestServer


class Test(E2ECase):
    def test(self) -> None:
        test_setup = End2EndTestSetup(path_to_test_file=__file__)

        with SDocTestServer(
            input_path=test_setup.path_to_sandbox
        ) as test_server:
            self.open(test_server.get_host_and_port())

            screen_project_index = Screen_ProjectIndex(self)
            screen_project_index.assert_on_screen()
            screen_project_index.do_click_on_first_document()

            self.clear_local_storage()

            screen_table = ViewType_Selector(self).do_go_to_table()
            screen_table.assert_on_screen_table()
            screen_table.do_toggle_edit_mode()

            row = '[data-testid="document-config-metadata-row-custom_meta_0"]'
            field = f'{row} [data-testid="document-config-metadata-field"]'
            editor = '[data-testid="form-field-metadata-custom_meta_0"]'
            error = (
                '[data-testid="document-config-metadata-error-custom_meta_0"]'
            )

            self.click(field)
            self.type(editor, "1")
            self.find_element(editor).send_keys(Keys.BACKSPACE)
            screen_table.do_save_inline_cell_by_outside_click()

            self.assert_exact_text("Value must not be empty.", error)
            assert self.get_attribute(editor, "errors") == "true"
            assert len(self.find_elements(error)) == 1
            assert self.get_text(editor) == ""
            assert (
                self.get_text(
                    '[data-testid="document-config-metadata-row-custom_meta_1"] '
                    "sdoc-autogen"
                )
                == "Second value"
            )

            self.click(field)
            screen_table.do_cancel_inline_cell_by_escape()
            self.assert_text("First value", selector=row)
            self.assert_element_not_present(error)

            self.click(field)
            self.type(editor, "1")
            self.find_element(editor).send_keys(Keys.BACKSPACE)
            screen_table.do_save_inline_cell_by_outside_click()

            self.click(field)
            self.type(editor, "Corrected value")
            screen_table.do_save_inline_cell_by_outside_click()

            # The corrected text is visible inside the open editor before the
            # queued save reaches the server. Wait until the response replaces
            # the editor with display markup. This proves that the server saved
            # the correction before the test closes the server and compares the
            # document on disk.
            self.assert_element_not_present(editor)
            self.assert_text("Corrected value", selector=row)
            self.assert_element_not_present(error)

        assert test_setup.compare_sandbox_and_expected_output()
