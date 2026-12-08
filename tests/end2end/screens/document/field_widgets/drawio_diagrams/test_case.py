"""
@relation(SDOC-SRS-208, SDOC-SRS-214, scope=file)
"""

import os
from pathlib import Path

from selenium.webdriver.common.by import By

from tests.end2end.e2e_case import E2ECase
from tests.end2end.end2end_test_setup import End2EndTestSetup
from tests.end2end.helpers.components.drawio_widget import DrawioWidget
from tests.end2end.helpers.drawio.fake_drawio_server import FakeDrawioServer
from tests.end2end.helpers.screens.project_index.screen_project_index import (
    Screen_ProjectIndex,
)
from tests.end2end.server import SDocTestServer

# RST: the document has MIDs, so a new diagram goes into _assets/<MID>/.
# The shared diagram has only a PNG file, outside the folder of the node.
# The ordinary image shot.svg is 40 x 20 pixels.
#
# Markdown: the document has no MIDs, so a new diagram goes into the folder
# named by the UID of the node.

RST_NODE_MID = "9e8d7c6b5a4f4e3d8c2b1a0f9e8d7c6b"


def read(path: str) -> str:
    with Path(path).open(encoding="utf8") as file:
        return file.read()


class Test(E2ECase):
    def test(self) -> None:
        test_setup = End2EndTestSetup(path_to_test_file=__file__)
        sandbox = test_setup.path_to_sandbox

        with FakeDrawioServer() as drawio_server:
            config_path = drawio_server.write_strictdoc_config(sandbox)
            with SDocTestServer(
                input_path=sandbox, config_path=config_path
            ) as test_server:
                self.open(test_server.get_host_and_port())

                #
                # RST.
                #
                screen_project_index = Screen_ProjectIndex(self)
                # The project tree lists the documents by file name.
                screen_document = screen_project_index.do_click_on_the_document(
                    2
                )
                screen_document.assert_header_document_title("RST")
                form = (
                    screen_document.get_node().do_open_form_edit_requirement()
                )
                form.assert_on_form()
                widget = DrawioWidget(self, "STATEMENT")

                # The image references are highlighted. The reference that
                # holds the caret has the stronger highlight.
                widget.assert_highlighted_diagrams(2)
                widget.do_place_caret_after("Intro.")
                widget.assert_active_diagram(None)

                # An existing diagram with only a PNG file: Save writes the
                # PNG in place and adds the SVG next to it. The reference
                # stays as it was.
                widget.do_place_caret_after(":alt: Shared")
                widget.wait_for_active_diagram("_assets/shared.drawio.png")
                widget.do_open_editor_for_diagram_after(":alt: Shared")
                widget.assert_file_name("shared.drawio.png")
                widget.assert_loaded_diagram("PNG shared v1")
                widget.do_draw_and_save("shared v2")
                widget.assert_modal_closed()
                assert (
                    read(os.path.join(sandbox, "_assets/shared.drawio.svg"))
                    == '<svg content="shared v2"/>'
                )
                assert (
                    read(os.path.join(sandbox, "_assets/shared.drawio.png"))
                    == "PNG shared v2"
                )

                # A new diagram: the name input holds a free name, Save
                # writes both files into the folder of the node, and the
                # wildcard reference goes on the blank line.
                widget.do_place_caret_on_next_line("Intro.")
                widget.do_open_editor_for_new_diagram()
                widget.assert_name("diagram-1")
                widget.assert_loaded_diagram("NEW DIAGRAM")
                widget.do_type_name("flow")
                widget.do_draw_and_save("flow v1")
                widget.assert_modal_closed()
                widget.assert_highlighted_diagrams(3)
                widget.assert_field_text(
                    "Intro.\n"
                    "\n"
                    f".. image:: ./_assets/{RST_NODE_MID}/flow.drawio.*\n"
                    "\n"
                    ".. image:: _assets/shared.drawio.png\n"
                    "   :alt: Shared diagram\n"
                    "\n"
                    ".. image:: _assets/shot.svg\n"
                    "   :alt: Shot\n"
                )
                node_folder = os.path.join(sandbox, "_assets", RST_NODE_MID)
                assert (
                    read(os.path.join(node_folder, "flow.drawio.svg"))
                    == '<svg content="flow v1"/>'
                )
                assert (
                    read(os.path.join(node_folder, "flow.drawio.png"))
                    == "PNG flow v1"
                )

                # A new diagram never overwrites a file: the modal shows the
                # error and stays open. Close leaves the field as it was.
                widget.do_place_caret_on_next_line("Intro.")
                widget.do_open_editor_for_new_diagram()
                widget.do_type_name("flow")
                widget.do_draw_and_save("flow v2")
                widget.assert_error(
                    "A diagram with the name flow already exists."
                )
                widget.assert_modal_open()
                widget.do_close()
                assert (
                    read(os.path.join(node_folder, "flow.drawio.svg"))
                    == '<svg content="flow v1"/>'
                )

                # The editor opens the SVG file of the new diagram. Exit
                # closes the modal.
                widget.do_open_editor_for_diagram_after("flow.drawio.*")
                widget.assert_file_name("flow.drawio.*")
                widget.assert_loaded_diagram('<svg content="flow v1"/>')
                widget.do_exit_editor()

                # An ordinary image: the editor gets a new diagram with the
                # image as a locked shape at its natural size. Save writes
                # the diagram next to the image, under the name of the
                # image, and the reference names the diagram and keeps its
                # option. The image file stays.
                widget.do_place_caret_after(":alt: Shot")
                widget.assert_edit_button_title("Draw on image")
                widget.do_open_editor_for_diagram_after(":alt: Shot")
                widget.assert_name("shot")
                widget.assert_loaded_diagram_contains(
                    [
                        "shape=image;image=data:image/svg+xml,",
                        "locked=1",
                        'width="40" height="20"',
                    ]
                )
                widget.do_draw_and_save("shot v1")
                widget.assert_modal_closed()
                widget.assert_field_text(
                    "Intro.\n"
                    "\n"
                    f".. image:: ./_assets/{RST_NODE_MID}/flow.drawio.*\n"
                    "\n"
                    ".. image:: _assets/shared.drawio.png\n"
                    "   :alt: Shared diagram\n"
                    "\n"
                    ".. image:: _assets/shot.drawio.*\n"
                    "   :alt: Shot\n"
                )
                assert (
                    read(os.path.join(sandbox, "_assets/shot.drawio.svg"))
                    == '<svg content="shot v1"/>'
                )
                assert Path(os.path.join(sandbox, "_assets/shot.svg")).is_file()
                # Now the reference is a diagram.
                widget.do_place_caret_after(":alt: Shot")
                widget.assert_edit_button_title("Edit diagram")

                # The page shows the SVG file of the wildcard reference.
                # Docutils writes an SVG image as <object>.
                form.do_form_submit()
                self.assert_element(
                    "//object[contains(@data, 'flow.drawio.svg')]", by=By.XPATH
                )

                #
                # Markdown.
                #
                self.open(test_server.get_host_and_port())
                screen_document = screen_project_index.do_click_on_the_document(
                    1
                )
                screen_document.assert_header_document_title("Markdown")
                form = (
                    screen_document.get_node().do_open_form_edit_requirement()
                )
                form.assert_on_form()

                widget.do_place_caret_on_next_line("Intro.")
                widget.do_open_editor_for_new_diagram()
                widget.assert_name("diagram-1")
                widget.do_draw_and_save("md v1")
                widget.assert_modal_closed()
                widget.assert_field_text(
                    "Intro.\n"
                    "\n"
                    "![](./_assets/MD-1/diagram-1.drawio.svg)\n"
                    "\n"
                    "More.\n"
                )
                assert Path(
                    os.path.join(sandbox, "_assets/MD-1/diagram-1.drawio.png")
                ).is_file()
