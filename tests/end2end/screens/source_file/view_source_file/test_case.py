"""
@relation(SDOC-SRS-36, scope=file)
"""

import os
from typing import TYPE_CHECKING

from tests.end2end.e2e_case import E2ECase
from tests.end2end.helpers.screens.project_index.screen_project_index import (
    Screen_ProjectIndex,
)
from tests.end2end.server import SDocTestServer

if TYPE_CHECKING:
    from tests.end2end.helpers.screens.source_coverage.screen_source_coverage import (
        Screen_SourceCoverage,
    )
    from tests.end2end.helpers.screens.source_file_coverage.screen_source_file_coverage import (
        Screen_SourceFileCoverage,
    )

path_to_this_test_file_folder = os.path.dirname(os.path.abspath(__file__))


class Test(E2ECase):
    def test(self) -> None:
        with SDocTestServer(
            input_path=path_to_this_test_file_folder
        ) as test_server:
            self.open(test_server.get_host_and_port())

            screen_project_index = Screen_ProjectIndex(self)
            screen_project_index.assert_on_screen()
            screen_project_index.assert_link_to_source_coverage_present()

            screen_source_coverage: Screen_SourceCoverage = (
                screen_project_index.do_click_on_source_coverage_link()
            )
            screen_source_coverage.assert_on_screen()

            screen_source_coverage.assert_contains_text("strictdoc_config.py")
            screen_source_coverage.assert_contains_text("file.test.py")

            screen_source_file_coverage: Screen_SourceFileCoverage = (
                screen_source_coverage.do_click_on_file("file.test.py")
            )
            screen_source_file_coverage.assert_on_screen()
