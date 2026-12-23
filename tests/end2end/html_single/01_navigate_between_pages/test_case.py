"""
Navigate between the pages of a single-file export.

The single-file export shows the pages of the HTML export, follows the
links between them and keeps the browser history.

@relation(SDOC-SRS-218, scope=file)
"""

import os

from tests.end2end.e2e_case import E2ECase
from tests.end2end.html_single.html_single_test_exporter import (
    HTMLSingleTestExporter,
)

path_to_this_test_file_folder = os.path.dirname(os.path.abspath(__file__))

SELECTOR_FRAME = "iframe.strictdoc-html-single-frame"


class Test(E2ECase):
    def enter_page(self) -> None:
        # The loader replaces the iframe on every navigation.
        self.switch_to_default_content()
        self.switch_to_frame(SELECTOR_FRAME)

    def test(self) -> None:
        with HTMLSingleTestExporter(
            input_path=path_to_this_test_file_folder
        ) as exporter:
            self.open(exporter.get_file_uri("Single_file_test.html"))

            # The file starts with the project index.
            self.enter_page()
            self.assert_text("Single-file document")

            # A link to a document opens the document in the same file.
            self.click('a[href*="input.sdoc.html"]')
            self.enter_page()
            self.assert_text("System X shall do A.")
            self.switch_to_default_content()
            assert self.get_current_url().endswith(
                "Single_file_test.html#/01_navigate_between_pages/input/input.sdoc.html"
            )

            # The back button returns to the project index.
            self.switch_to_default_content()
            self.go_back()
            self.enter_page()
            self.assert_text("Single-file document")
