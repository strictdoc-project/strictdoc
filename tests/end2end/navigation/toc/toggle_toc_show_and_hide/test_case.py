from typing import TYPE_CHECKING

from tests.end2end.e2e_case import E2ECase
from tests.end2end.end2end_test_setup import End2EndTestSetup
from tests.end2end.helpers.components.viewtype_selector import (
    ViewType_Selector,
)
from tests.end2end.helpers.screens.project_index.screen_project_index import (
    Screen_ProjectIndex,
)
from tests.end2end.server import SDocTestServer

if TYPE_CHECKING:
    from tests.end2end.helpers.components.toc import TOC


class Test(E2ECase):
    def test(self) -> None:
        test_setup = End2EndTestSetup(path_to_test_file=__file__)

        with SDocTestServer(
            input_path=test_setup.path_to_sandbox
        ) as test_server:
            self.open(test_server.get_host_and_port())

            screen_project_index = Screen_ProjectIndex(self)

            # Start: on the document tree.
            screen_project_index.assert_on_screen()

            # Go to document.
            screen_document = screen_project_index.do_click_on_first_document()
            screen_toc: TOC = screen_document.get_toc()

            viewtype_selector = ViewType_Selector(self)

            # Toc is on the document view, opened.
            screen_document.assert_on_screen_document()
            screen_toc.assert_toc_opened()

            # Go to table view.
            screen_table = viewtype_selector.do_go_to_table()

            # Toc is on the table view, opened.
            screen_table.assert_on_screen_table()
            screen_toc.assert_toc_opened()

            # Hide the toc.
            screen_toc.do_toggle_toc()

            # Toc is on the table view, closed.
            screen_table.assert_on_screen_table()
            screen_toc.assert_toc_closed()

            # Go back to document view.
            screen_document = viewtype_selector.do_go_to_document()
            # Toc is on the document view, closed.
            screen_document.assert_on_screen_document()
            screen_toc.assert_toc_closed()

            # Show the toc.
            screen_toc.do_toggle_toc()

            # Toc is open.
            screen_document.assert_on_screen_document()
            screen_toc.assert_toc_opened()

        assert test_setup.compare_sandbox_and_expected_output()
