from tests.end2end.e2e_case import E2ECase
from tests.end2end.end2end_test_setup import End2EndTestSetup
from tests.end2end.helpers.components.node.node import Node
from tests.end2end.helpers.screens.document.screen_document import (
    Screen_Document,
)
from tests.end2end.helpers.screens.project_index.screen_project_index import (
    Screen_ProjectIndex,
)
from tests.end2end.server import SDocTestServer

# The test moves the node closest to the viewport top, which the viewport
# controller uses as its anchor. For the viewport, a moved anchor is deleted:
# the viewport must not follow it to its new place.
#
# Each step moves another node of the same document, from the simplest case
# to the case most likely to break. Each step starts by placing its node in
# the viewport, so it depends only on the node order, not on the previous
# scroll position. Every node that a step moves goes above Filler
# requirement 02, which is the first node after step 1, so the steps do not
# change the nodes that the later steps use.


class Test(E2ECase):
    def node_with_anchor(self, anchor: str) -> Node:
        return Node(self, node_xpath=f"//sdoc-node[.//*[@id='{anchor}']]")

    def test(self) -> None:
        test_setup = End2EndTestSetup(path_to_test_file=__file__)

        with SDocTestServer(
            input_path=test_setup.path_to_sandbox
        ) as test_server:
            self.open(test_server.get_host_and_port())

            screen_project_index = Screen_ProjectIndex(self)
            screen_project_index.assert_on_screen()

            screen_document = screen_project_index.do_click_on_first_document()
            screen_document.assert_on_screen_document()

            # Step 1: the start of the document. The viewport shows the
            # document title, which has no anchor, so the first requirement
            # is the anchor, below the viewport top. Nothing above it changes
            # when it moves down, so the scroll position must stay as it is,
            # and the second requirement takes the place of the first one.
            moved_top = screen_document.get_anchor_viewport_top("REQ-001")
            modal = self.node_with_anchor("REQ-001").do_open_move_node_modal()
            modal.do_click_after("Filler requirement 20")
            modal.do_confirm_move()
            modal.assert_success()
            modal.do_close_modal_with_button()
            # The expected position is also the position right after the
            # content is replaced, before the controller runs. Watch it for a
            # while instead of a single check, so that a controller that
            # follows the moved node one frame later is also caught.
            screen_document.assert_anchor_viewport_top_stable(
                "REQ-002", moved_top
            )

            # Step 2: a requirement at the viewport top moves above the
            # viewport. Without restoration, everything between its new and
            # old places moves down by its height. The next requirement must
            # take its place at the viewport top. The controller restores the
            # position one frame after the content is replaced, so the checks
            # wait for it.
            self._move_top_node_above_viewport(
                screen_document,
                moved_anchor="REQ-005",
                next_anchor="REQ-006",
            )

            # Step 3: the same for a section. The document DOM is flat: the
            # child requirements follow the section as separate nodes and
            # move together with it. The node after the children must take
            # the place of the section, not a child that moved with it.
            self._move_top_node_above_viewport(
                screen_document,
                moved_anchor="SECT-MOVED",
                next_anchor="REQ-011",
            )

            # Step 4: the end of the document. The last section is taller
            # than the viewport, so it can be at the viewport top while its
            # children fill the rest of the document. When it moves above the
            # viewport, no node follows it, and the viewport must show the end
            # of the document.
            screen_document.do_scroll_anchor_to_viewport_top("SECT-END")
            modal = self.node_with_anchor("SECT-END").do_open_move_node_modal()
            modal.do_click_before("Filler requirement 02")
            modal.do_confirm_move()
            modal.assert_success()
            screen_document.assert_content_viewport_scrolled_to_end()
            modal.do_close_modal_with_button()
            screen_document.assert_content_viewport_scrolled_to_end()

        assert test_setup.compare_sandbox_and_expected_output()

    def _move_top_node_above_viewport(
        self,
        screen_document: Screen_Document,
        *,
        moved_anchor: str,
        next_anchor: str,
    ) -> None:
        # The document continues far below the moved node, so the end of the
        # document does not limit the scroll position.
        screen_document.do_scroll_anchor_to_viewport_top(moved_anchor)
        moved_top = screen_document.get_anchor_viewport_top(moved_anchor)

        # Opening the move modal hovers the moved node. The node is visible,
        # so the hover must not scroll, and the node is still the anchor when
        # the move starts.
        modal = self.node_with_anchor(moved_anchor).do_open_move_node_modal()
        screen_document.assert_anchor_viewport_top_close(
            moved_anchor, moved_top
        )

        modal.do_click_before("Filler requirement 02")
        modal.do_confirm_move()
        modal.assert_success()
        screen_document.assert_anchor_viewport_top_close(next_anchor, moved_top)

        # Closing the modal keeps the position.
        modal.do_close_modal_with_button()
        screen_document.assert_anchor_viewport_top_close(next_anchor, moved_top)
