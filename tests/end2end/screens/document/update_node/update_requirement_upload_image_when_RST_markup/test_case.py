"""
@relation(SDOC-LLR-214, scope=file)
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

            requirement = screen_document.get_node()

            form_edit_requirement: Form_EditRequirement = (
                requirement.do_open_form_edit_requirement()
            )

            form_edit_requirement.assert_on_form()

            screen_document.set_editable_caret_after_text(
                "STATEMENT", "Drop the second file here."
            )
            screen_document.do_drop_image_to_requirement(
                "STATEMENT",
                "./tests/end2end/screens/document/update_node/update_requirement_upload_image_webp/picture.webp",
            )

            statement_text = self.get_text(
                "[data-testid='form-field-STATEMENT']"
            )
            rationale_text = self.get_text(
                "[data-testid='form-field-RATIONALE']"
            )
            assert "picture.*" in statement_text
            assert "picture.svg" not in statement_text
            assert "picture.svg" in rationale_text
            assert "picture.*" not in rationale_text

            screen_document.set_editable_caret_after_text(
                "RATIONALE", "Insert the unreferenced pair here."
            )
            screen_document.do_drop_image_to_requirement(
                "RATIONALE",
                "./tests/end2end/screens/document/update_node/update_requirement_upload_image_webp/picture.webp",
                uploaded_filenames=["unreferenced.webp"],
            )
            rationale_text = self.get_text(
                "[data-testid='form-field-RATIONALE']"
            )
            assert "picture.svg" in rationale_text
            assert "unreferenced.*" in rationale_text

            form_edit_requirement.do_form_submit()

        assert test_setup.compare_sandbox_and_expected_output()
