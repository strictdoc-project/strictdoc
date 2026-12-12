from typing import TYPE_CHECKING

from tests.end2end.e2e_case import E2ECase
from tests.end2end.end2end_test_setup import End2EndTestSetup
from tests.end2end.helpers.screens.project_index.screen_project_index import (
    Screen_ProjectIndex,
)
from tests.end2end.server import SDocTestServer

if TYPE_CHECKING:
    from tests.end2end.helpers.components.collapsible_list import (
        CollapsibleList,
    )


class Test(E2ECase):
    def test(self) -> None:
        test_setup = End2EndTestSetup(path_to_test_file=__file__)

        with SDocTestServer(
            input_path=test_setup.path_to_sandbox
        ) as test_server:
            self.open(test_server.get_host_and_port())

            screen_project_index = Screen_ProjectIndex(self)

            screen_project_index.assert_on_screen()
            screen_project_index.assert_contains_document("Document title")

            screen_document = screen_project_index.do_click_on_first_document()

            screen_document.assert_on_screen_document()
            screen_document.assert_header_document_title("Document title")
            screen_document.assert_text("Hello world!")

            collapsible_list: CollapsibleList = (
                screen_document.get_collapsible_list()
            )

            collapsible_list.do_bulk_expand_all()

            collapsible_list.assert_is_expanded("Section 1 title")
            collapsible_list.assert_is_expanded("Section 2 title")
            collapsible_list.assert_visible("Section 1 title")
            collapsible_list.assert_visible("Section 2 title")
            collapsible_list.assert_visible("Nested section 1 title")
            collapsible_list.assert_visible("Nested section 2 title")
            collapsible_list.assert_all_is_expanded()

            # Test single item.

            collapsible_list.do_toggle_collapsible("Section 1 title")
            collapsible_list.do_toggle_collapsible("Section 2 title")

            collapsible_list.assert_is_collapsed("Section 1 title")
            collapsible_list.assert_is_collapsed("Section 2 title")
            collapsible_list.assert_visible("Section 1 title")
            collapsible_list.assert_visible("Section 2 title")
            collapsible_list.assert_visible_not("Nested section 1 title")
            collapsible_list.assert_visible_not("Nested section 2 title")

            collapsible_list.assert_all_is_collapsed()

            collapsible_list.do_toggle_collapsible("Section 1 title")
            collapsible_list.do_toggle_collapsible("Section 2 title")

            collapsible_list.assert_is_expanded("Section 1 title")
            collapsible_list.assert_is_expanded("Section 2 title")
            collapsible_list.assert_visible("Section 1 title")
            collapsible_list.assert_visible("Section 2 title")
            collapsible_list.assert_visible("Nested section 1 title")
            collapsible_list.assert_visible("Nested section 2 title")

            collapsible_list.assert_all_is_expanded()

            # Test branch bulk operation.

            collapsible_list.do_bulk_collapse_branch("Section 1 title")
            collapsible_list.assert_visible_not("Nested section 1 title")
            collapsible_list.assert_visible_not("Nested section 11 title")
            collapsible_list.do_toggle_collapsible("Section 1 title")
            collapsible_list.assert_visible_not("Nested section 11 title")

            collapsible_list.do_toggle_collapsible("Section 1 title")
            collapsible_list.assert_visible_not("Nested section 1 title")
            collapsible_list.do_bulk_expand_branch("Section 1 title")
            collapsible_list.assert_visible("Nested section 11 title")

            collapsible_list.assert_all_is_expanded()
            collapsible_list.assert_visible("Nested section 1 title")
            collapsible_list.assert_visible("Nested section 2 title")

            # Test branch bulk operation with key.
            collapsible_list.assert_all_is_expanded()
            collapsible_list.do_bulk_collapse_branch_with_key("Section 1 title")
            collapsible_list.do_bulk_expand_branch_with_key("Section 1 title")

            # Test general bulk operation.

            collapsible_list.assert_bulk_panel()
            collapsible_list.assert_bulk_button_collapse_all()
            collapsible_list.assert_bulk_button_expand_all()

            # Has trivial state:
            collapsible_list.assert_all_is_expanded()
            collapsible_list.assert_visible("Nested section 1 title")
            # Make trivial state:
            collapsible_list.do_bulk_collapse_all()
            collapsible_list.assert_visible_not("Nested section 1 title")
            # Trivial state do not snapshot/undo:
            collapsible_list.assert_handler_has_not_undo("collapse")
            collapsible_list.assert_handler_has_not_undo("expand")

            # Make non-trivial state:
            collapsible_list.assert_all_is_collapsed()
            collapsible_list.assert_visible_not("Nested section 1 title")
            collapsible_list.do_bulk_expand_branch("Section 1 title")
            # Has non-trivial state.
            collapsible_list.assert_visible("Nested section 1 title")
            collapsible_list.assert_visible_not("Nested section 2 title")
            # Click bulk and check undo option:
            collapsible_list.do_bulk_expand_all()
            collapsible_list.assert_handler_has_undo("expand")
            collapsible_list.do_bulk_collapse_all()
            collapsible_list.assert_handler_has_undo("collapse")
            collapsible_list.do_undo_from("collapse")
            # Has non-trivial state back:
            collapsible_list.assert_visible("Nested section 1 title")
            collapsible_list.assert_visible_not("Nested section 2 title")

            # Test session storage.

            self.refresh()
            # Has non-trivial state not lost after refresh:
            collapsible_list.assert_visible("Nested section 1 title")
            collapsible_list.assert_visible_not("Nested section 2 title")

            collapsible_list.do_bulk_collapse_branch("Section 1 title")
            collapsible_list.assert_all_is_collapsed()
            self.refresh()
            # Has state not lost after refresh:
            collapsible_list.assert_all_is_collapsed()

        assert test_setup.compare_sandbox_and_expected_output()
