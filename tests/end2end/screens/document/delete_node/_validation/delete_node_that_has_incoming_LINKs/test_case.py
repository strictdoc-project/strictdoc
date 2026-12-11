"""
@relation(SDOC-SRS-162, scope=file)
"""

from tests.end2end.e2e_case import E2ECase
from tests.end2end.end2end_test_setup import End2EndTestSetup
from tests.end2end.helpers.components.confirm import Confirm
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
            screen_project_index.assert_contains_document("Document 1")

            screen_document = screen_project_index.do_click_on_first_document()

            screen_document.assert_on_screen_document()

            section = screen_document.get_node(3)
            section.assert_requirement_title("Linked-to requirement")
            section.do_delete_node(proceed_with_confirm=False)

            screen_document.assert_text(
                "Cannot remove node '1. Linked-to requirement' with incoming LINKs from: "
                "'REQUIREMENT with no title/UID' -> 'REQ-001', "
                "'REQUIREMENT with no title/UID' -> 'REQ-001'."
            )
            Confirm(self).assert_confirm_action_disabled()

        assert test_setup.compare_sandbox_and_expected_output()
