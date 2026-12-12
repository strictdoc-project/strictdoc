"""
@relation(SDOC-LLR-215, scope=file)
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
    """
    Test image upload on newly created node.
    """

    def test(self) -> None:
        test_setup = End2EndTestSetup(path_to_test_file=__file__)

        # Run server.
        with SDocTestServer(
            input_path=test_setup.path_to_sandbox
        ) as test_server:
            self.open(test_server.get_host_and_port())

            screen_document_tree = Screen_ProjectIndex(self)

            screen_document_tree.assert_on_screen()
            screen_document_tree.assert_contains_document("Document 1")

            screen_document = screen_document_tree.do_click_on_first_document()

            screen_document.assert_on_screen_document()
            screen_document.assert_header_document_title("Document 1")

            root_node = screen_document.get_root_node()
            root_node_menu = root_node.do_open_node_menu()
            form_edit_requirement: Form_EditRequirement = (
                root_node_menu.do_node_add_requirement_first()
            )

            form_edit_requirement.do_fill_in_field_title("First title")

            screen_document.do_drop_image_to_requirement(
                "STATEMENT",
                "./tests/end2end/screens/document/create_requirement/create_requirement_upload_image_when_mid_disabled/picture.svg",
            )

            self.assert_text(
                "Image upload failed: picture.svg.",
                "[data-testid='image-upload-failed-message']",
            )
            self.assert_text(
                "Please save the requirement first before uploading any images.",
                "[data-testid='image-upload-failed-message']",
            )
            self.assert_element_not_present(
                "[data-testid='image-upload-placeholder']"
            )

            form_edit_requirement.do_form_submit()

        assert test_setup.compare_sandbox_and_expected_output()
