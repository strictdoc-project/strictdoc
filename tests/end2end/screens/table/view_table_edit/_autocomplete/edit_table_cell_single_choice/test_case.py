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
            screen_project_index.assert_contains_document("Document")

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

            # Count requests in the browser to verify that blur and the
            # following outside click produce one logical save.
            self.execute_script(
                """
                window.tableUpdatePostCount = 0;
                const originalFetch = window.fetch.bind(window);
                window.fetch = function (...args) {
                    const [url, options = {}] = args;
                    if (
                        url === "/actions/table/update_node_field" &&
                        options.method === "POST"
                    ) {
                        window.tableUpdatePostCount += 1;
                    }
                    return originalFetch(...args);
                };
                """
            )

            #
            # Text 'act' in field STATUS should be autocompleted to 'Active'.
            #
            screen_table.do_cell_autocomplete(node_mid, "STATUS", "act")

            screen_table.do_submit_cell_autocomplete()
            screen_table.wait_for_cell_save_applied(node_mid, "STATUS")

            screen_table.assert_cell_dom_text(node_mid, "STATUS", "Active")
            assert (
                self.execute_script("return window.tableUpdatePostCount") == 1
            )

            screen_table.do_toggle_edit_mode()
            screen_table.assert_edit_mode_off()

        assert test_setup.compare_sandbox_and_expected_output()
