"""
@relation(SDOC-SRS-208, SDOC-SRS-214, scope=file)
"""

import os

from selenium.webdriver.common.by import By

from tests.end2end.e2e_case import E2ECase
from tests.end2end.end2end_test_setup import End2EndTestSetup
from tests.end2end.helpers.components.drawio_widget import DrawioWidget
from tests.end2end.helpers.components.viewtype_selector import ViewType_Selector
from tests.end2end.helpers.drawio.fake_drawio_server import FakeDrawioServer
from tests.end2end.helpers.screens.project_index.screen_project_index import (
    Screen_ProjectIndex,
)
from tests.end2end.server import SDocTestServer

# The node has neither a MID nor a UID, so a new diagram goes directly into
# _assets/, which does not exist yet.


class Test(E2ECase):
    def test(self):
        test_setup = End2EndTestSetup(path_to_test_file=__file__)
        sandbox = test_setup.path_to_sandbox

        with FakeDrawioServer() as drawio_server:
            config_path = drawio_server.write_strictdoc_config(sandbox)
            with SDocTestServer(
                input_path=sandbox, config_path=config_path
            ) as test_server:
                self.open(test_server.get_host_and_port())

                screen_project_index = Screen_ProjectIndex(self)
                screen_project_index.assert_on_screen()
                screen_document = (
                    screen_project_index.do_click_on_first_document()
                )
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

                widget = DrawioWidget(self, "STATEMENT")
                widget.do_place_caret_on_next_line("Text.")
                widget.do_open_editor_for_new_diagram()
                widget.assert_name("diagram-1")

                # Escape neither closes the modal nor cancels the cell.
                widget.do_press_escape_in_name()
                widget.assert_modal_open()
                screen_table.assert_cell_is_inline_editing(
                    node_mid, "STATEMENT"
                )

                # Save writes the reference, and the cell stays in edit mode.
                widget.do_draw_and_save("table v1")
                widget.assert_modal_closed()
                screen_table.assert_cell_is_inline_editing(
                    node_mid, "STATEMENT"
                )
                widget.assert_field_text(
                    "Text.\n"
                    "\n"
                    ".. image:: ./_assets/diagram-1.drawio.*\n"
                    "\n"
                    "More text.\n"
                )
                assert os.path.isfile(
                    os.path.join(sandbox, "_assets/diagram-1.drawio.svg")
                )

                screen_table.do_save_inline_cell_by_outside_click()
                screen_table.wait_for_cell_save_applied(node_mid, "STATEMENT")
                self.assert_element(
                    "//object[contains(@data, 'diagram-1.drawio.svg')]",
                    by=By.XPATH,
                )
