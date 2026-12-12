"""
@relation(SDOC-SRS-57, scope=file)
"""

from typing import TYPE_CHECKING

from tests.end2end.e2e_case import E2ECase
from tests.end2end.end2end_test_setup import End2EndTestSetup
from tests.end2end.helpers.screens.project_index.screen_project_index import (
    Screen_ProjectIndex,
)
from tests.end2end.server import SDocTestServer

if TYPE_CHECKING:
    from tests.end2end.helpers.screens.document.form_edit_config import (
        Form_EditConfig,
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
            screen_project_index.assert_contains_document(
                "Example writing guide"
            )

            screen_document = screen_project_index.do_click_on_first_document()

            screen_document.assert_on_screen_document()
            screen_document.assert_header_document_title(
                "Example writing guide"
            )

            root_node = screen_document.get_root_node()
            root_node.assert_document_metadata_contains(
                "name", "example-writing-guide"
            )
            root_node.assert_document_metadata_contains("Author", "Jane Doe")

            root_node.assert_document_version_contains("1.10")

            form_config: Form_EditConfig = root_node.do_open_form_edit_config()

            form_config.do_fill_in_document_version("1.11")

            form_config.do_open_tab("Metadata")

            new_metadata_mid = form_config.do_form_add_field_metadata()
            form_config.do_fill_in_field_name(new_metadata_mid, "OWNER")
            form_config.do_fill_in_field_value(
                new_metadata_mid, "Documentation team"
            )
            form_config.do_form_submit()

            root_node.assert_document_metadata_contains(
                "name", "example-writing-guide"
            )
            root_node.assert_document_metadata_contains("Author", "Jane Doe")
            root_node.assert_document_metadata_contains(
                "OWNER", "Documentation team"
            )
            root_node.assert_document_version_contains("1.11")

        assert test_setup.compare_sandbox_and_expected_output()
