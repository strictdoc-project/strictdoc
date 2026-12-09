"""
@relation(SDOC-SRS-106, scope=file)
"""

from typing import TYPE_CHECKING

from tests.end2end.e2e_case import E2ECase
from tests.end2end.end2end_test_setup import End2EndTestSetup
from tests.end2end.helpers.screens.project_index.screen_project_index import (
    Screen_ProjectIndex,
)
from tests.end2end.server import SDocTestServer

if TYPE_CHECKING:
    from tests.end2end.helpers.screens.document.form_edit_requirement import (
        Form_EditRequirement,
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
            screen_project_index.assert_contains_document("Document 1")

            screen_document = screen_project_index.do_click_on_first_document()

            screen_document.assert_on_screen_document()
            screen_document.assert_header_document_title("Document 1")

            #
            # Section exists.
            #

            section = screen_document.get_node()
            section.assert_requirement_title("First title", "1")

            #
            # Requirement is added as a child of the Section.
            #

            section_menu = section.do_open_node_menu()
            form_edit_requirement: Form_EditRequirement = (
                section_menu.do_node_add_element_child("TEST_CASE")
            )
            form_edit_requirement.do_fill_in_field_uid("TEST-1")
            form_edit_requirement.do_fill_in_field_title("Unit test ABC")
            form_edit_requirement.do_fill_in_field_statement("Shall test foo.")
            form_edit_requirement.do_form_submit()

            #
            # Expected for Requirement.
            #

            requirement = screen_document.get_node(2)

            requirement.assert_requirement_title("Unit test ABC", "1.1")
            screen_document.assert_toc_contains("Unit test ABC")

        assert test_setup.compare_sandbox_and_expected_output()
