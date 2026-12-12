from typing import TYPE_CHECKING

from tests.end2end.e2e_case import E2ECase
from tests.end2end.end2end_test_setup import End2EndTestSetup
from tests.end2end.helpers.screens.project_index.screen_project_index import (
    Screen_ProjectIndex,
)
from tests.end2end.server import SDocTestServer

if TYPE_CHECKING:
    from tests.end2end.helpers.components.node.document_root import (
        Form_EditConfig,
    )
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

            document_node = screen_document.get_root_node()
            form_edit_document: Form_EditConfig = (
                document_node.do_open_form_edit_config()
            )
            form_edit_document.do_fill_in_document_uid("DOC-2")
            form_edit_document.do_form_submit_and_catch_error(
                "Renaming a document UID when the document has incoming links is not supported yet. Please delete all incoming links first."
            )
            form_edit_document.do_form_cancel()

            text_node_1 = screen_document.get_node(1)
            form_edit_requirement: Form_EditRequirement = (
                text_node_1.do_open_form_edit_requirement()
            )

            form_edit_requirement.do_fill_in_field_uid("REQ-3")
            form_edit_requirement.do_form_submit_and_catch_error(
                "Renaming a node UID when the node has incoming links is not supported yet. Please delete all incoming links first."
            )

            form_edit_requirement.do_clear_field("UID")
            form_edit_requirement.do_form_submit_and_catch_error(
                "Renaming a node UID when the node has incoming links is not supported yet. Please delete all incoming links first."
            )

        assert test_setup.compare_sandbox_and_expected_output()
