import os
from typing import TYPE_CHECKING

from tests.end2end.e2e_case import E2ECase
from tests.end2end.helpers.screens.project_index.screen_project_index import (
    Screen_ProjectIndex,
)
from tests.end2end.server import SDocTestServer

if TYPE_CHECKING:
    from tests.end2end.helpers.screens.project_statistics.project_statistics import (
        Screen_ProjectStatistics,
    )

path_to_this_test_file_folder = os.path.dirname(os.path.abspath(__file__))


class Test(E2ECase):
    def test(self) -> None:
        with SDocTestServer(
            input_path=path_to_this_test_file_folder,
            config_path=os.path.join(
                path_to_this_test_file_folder,
                "custom",
                "folder",
                "strictdoc_config.py",
            ),
        ) as test_server:
            self.open(test_server.get_host_and_port())

            screen_project_index = Screen_ProjectIndex(self)
            screen_project_index.assert_on_screen()
            screen_project_index.assert_link_to_project_statistics_present()

            screen_requirements_coverage: Screen_ProjectStatistics = (
                screen_project_index.do_click_on_project_statistics_link()
            )
            screen_requirements_coverage.assert_on_screen()
