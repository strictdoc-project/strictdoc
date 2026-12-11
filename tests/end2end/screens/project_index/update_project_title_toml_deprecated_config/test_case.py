"""
@relation(SDOC-SRS-72, scope=file)
"""

import os
import shutil

from tests.end2end.conftest import (
    DOWNLOADED_FILES_PATH,
    DOWNLOADED_FILES_XDIST_GROUP,
)
from tests.end2end.e2e_case import E2ECase
from tests.end2end.end2end_test_setup import End2EndTestSetup
from tests.end2end.helpers.screens.project_index.screen_project_index import (
    Screen_ProjectIndex,
)
from tests.end2end.server import SDocTestServer

path_to_expected_downloaded_file = os.path.join(
    DOWNLOADED_FILES_PATH, "export.reqif"
)


@DOWNLOADED_FILES_XDIST_GROUP
class Test(E2ECase):
    def test(self) -> None:
        shutil.rmtree(DOWNLOADED_FILES_PATH, ignore_errors=True)

        test_setup = End2EndTestSetup(path_to_test_file=__file__)

        with SDocTestServer(
            input_path=test_setup.path_to_sandbox
        ) as test_server:
            self.open(test_server.get_host_and_port())

            screen_project_index = Screen_ProjectIndex(self)
            screen_project_index.assert_on_screen()

            screen_project_index.do_update_project_title("UPDATED TITLE")

            screen_project_index.assert_text(
                "Renaming project title is not supported with TOML config files. "
                "Switch from strictdoc.toml to strictdoc_config.py "
                "and try again."
            )

        assert test_setup.compare_sandbox_and_expected_output()
