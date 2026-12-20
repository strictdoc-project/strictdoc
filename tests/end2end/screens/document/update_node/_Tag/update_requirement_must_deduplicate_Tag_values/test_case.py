"""
@relation(SDOC-SRS-55, SDOC-SRS-120, scope=file)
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

            #
            # A value typed by hand with a duplicate tag is saved with each
            # tag only once. The comparison ignores the case, and the first
            # occurrence of a tag is kept.
            #
            form_edit_requirement.do_fill_in("TAGS", "Tag1, Tag2, tag1")

            form_edit_requirement.do_form_submit()

            screen_document.assert_text("Tag1, Tag2")

        assert test_setup.compare_sandbox_and_expected_output()
