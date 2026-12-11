"""
@relation(SDOC-SRS-208, scope=file)
"""

from selenium.webdriver.common.keys import Keys

from tests.end2end.e2e_case import E2ECase
from tests.end2end.end2end_test_setup import End2EndTestSetup
from tests.end2end.helpers.components.link_widget import LinkWidget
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
            screen_document = screen_project_index.do_click_on_first_document()
            screen_document.assert_on_screen_document()

            self.clear_local_storage()

            viewtype_selector = ViewType_Selector(self)
            screen_table = viewtype_selector.do_go_to_table()
            screen_table.assert_on_screen_table()

            node_mid = screen_table.get_node_mid_from_row(row_order=1)
            assert node_mid is not None

            screen_table.do_toggle_edit_mode()
            screen_table.assert_edit_mode_on()
            screen_table.do_open_inline_cell(node_mid, "STATEMENT")

            link_widget = LinkWidget(self, "STATEMENT")

            # The popup is visible in the narrow cell, and a click on it
            # does not save the cell.
            link_widget.do_place_caret_after("Text.")
            link_widget.do_type_at_caret(" See [LINK: target")
            link_widget.wait_for_options(["REQ-1"])
            link_widget.do_choose_by_click("REQ-1")
            screen_table.assert_cell_is_inline_editing(node_mid, "STATEMENT")

            # Escape closes only the popup, not the cell.
            link_widget.do_type_at_caret(" [LINK: ")
            link_widget.wait_for_options(["REQ-1"])
            link_widget.do_close_popup_by_escape()
            screen_table.assert_cell_is_inline_editing(node_mid, "STATEMENT")
            link_widget.do_type_at_caret(Keys.BACKSPACE * len(" [LINK: "))

            screen_table.do_save_inline_cell_by_outside_click()
            screen_table.wait_for_cell_save_applied(node_mid, "STATEMENT")
            screen_table.assert_cell_dom_text_contains(
                node_mid, "STATEMENT", "Target requirement"
            )

        assert test_setup.compare_sandbox_and_expected_output()
