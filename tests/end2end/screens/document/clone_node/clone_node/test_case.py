"""
@relation(SDOC-SRS-161, scope=file)
"""

import requests
from selenium.webdriver.common.by import By

from tests.end2end.e2e_case import E2ECase
from tests.end2end.end2end_test_setup import End2EndTestSetup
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
            screen_document.assert_header_document_title("Document 1")

            # Assert clone button exists on Requirement.
            self.assert_element_present(
                "//*[@node-type='REQUIREMENT']"
                "//*[@data-testid='node-clone-action']",
                by=By.XPATH,
            )
            # Assert clone button does not exist on Section.
            section_xpath = "//sdoc-node[@node-type='SECTION']"
            self.assert_element_present(section_xpath, by=By.XPATH)
            self.assert_element_not_present(
                f"{section_xpath}//*[@data-testid='node-clone-action']",
                by=By.XPATH,
            )
            self.assert_element_not_present(
                f"{section_xpath}"
                "//*[@data-testid='node-clone-action-disabled']",
                by=By.XPATH,
            )

            section = self.find_element(section_xpath, by=By.XPATH)
            section_frame = section.find_element(
                By.XPATH, "parent::turbo-frame"
            )
            section_frame_id = section_frame.get_attribute("id")
            assert section_frame_id.startswith("article-")
            section_mid = section_frame_id.removeprefix("article-")

            clone_section_response = requests.get(
                f"{test_server.get_host_and_port()}"
                "/actions/document/clone_requirement"
                f"?reference_mid={section_mid}"
                "&context_document_mid=NOT_RELEVANT",
                timeout=10,
            )
            assert clone_section_response.status_code == 403
            assert clone_section_response.json() == {
                "detail": "Cloning is not supported for this node kind."
            }

            requirement = screen_document.get_node(2)
            requirement.assert_requirement_title("Requirement title", "2")
            requirement.assert_requirement_uid_contains("REQ-1")
            requirement.assert_requirement_statement_contains(
                "Requirement statement."
            )
            requirement.assert_requirement_rationale_contains(
                "Requirement rationale."
            )

            form_cloned_requirement = requirement.do_clone_requirement()
            form_cloned_requirement.do_form_submit()

        assert test_setup.compare_sandbox_and_expected_output()
