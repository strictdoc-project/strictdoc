from typing import TYPE_CHECKING

from selenium.webdriver.common.by import By
from seleniumbase import BaseCase

from tests.end2end.helpers.components.confirm import Confirm
from tests.end2end.helpers.components.node.add_node_menu import AddNode_Menu
from tests.end2end.helpers.constants import NBSP
from tests.end2end.helpers.screens.document.form_edit_included_document import (
    Form_EditIncludedDocument,
)
from tests.end2end.helpers.screens.document.form_edit_requirement import (
    Form_EditRequirement,
)

if TYPE_CHECKING:
    from tests.end2end.helpers.components.move_node_modal import (
        MoveNodeModal,
    )


class Node:  # pylint: disable=invalid-name
    """
    Base class for DocumentRoot, Section, Requirement.
    """

    def __init__(self, test_case: BaseCase, node_xpath: str) -> None:
        assert isinstance(test_case, BaseCase)
        assert isinstance(node_xpath, str)
        self.test_case: BaseCase = test_case
        self.node_xpath: str = node_xpath

    @staticmethod
    def create_from_node_number(
        test_case: BaseCase, node_order: int = 2
    ) -> "Node":
        xpath = f"(//sdoc-node)[{node_order}]"
        return Node(test_case=test_case, node_xpath=xpath)

    def assert_node_is_editable(self) -> None:
        """
        Assert the node has the attribute and the menu button.

        It makes sense for section & requirements nodes. The menu button may
        be invisible.

        The root node has its own method from DocumentRoot(Node):
        assert_root_node_is_editable().
        """
        # Should have the attribute.
        self.test_case.assert_attribute(
            f"{self.node_xpath}",
            "data-editable_node",
            "on",
            by=By.XPATH,
        )
        # Should have the menu button (may be invisible).
        self.test_case.assert_element_present(
            f"{self.node_xpath}//*[@data-testid='node-edit-action']",
            by=By.XPATH,
        )

    def assert_node_is_not_editable(self) -> None:
        """
        Assert the node does not have the menu button.

        It makes sense for section & requirements nodes (due to 'testid').
        The menu button might be invisible.
        """
        self.test_case.assert_element_not_present(
            f"{self.node_xpath}//*[@data-testid='node-edit-action']",
            by=By.XPATH,
        )

    def assert_node_is_deletable(self) -> None:
        """
        Assert the node has the menu delete button.

        It makes sense for section & requirements nodes. The button may be
        invisible.
        """
        self.test_case.assert_element_present(
            f"{self.node_xpath}//*[@data-testid='node-delete-action']",
            by=By.XPATH,
        )

    def assert_node_is_not_deletable(self) -> None:
        """
        Assert the node does not have the menu delete button.

        It makes sense for all nodes. The button may be invisible.
        """
        self.test_case.assert_element_not_present(
            f"{self.node_xpath}//*[@data-testid='node-delete-action']",
            by=By.XPATH,
        )

    def assert_node_has_menu(self) -> None:
        """
        Assert the node has the menu add button.

        It makes sense for all nodes. The button may be invisible.
        """
        self.test_case.assert_element_present(
            f"{self.node_xpath}//*[@data-testid='node-menu-handler']",
            by=By.XPATH,
        )

    def assert_node_has_not_menu(self) -> None:
        """
        Assert the node does not have the menu add button.

        It makes sense for all nodes. The button may be invisible.
        """
        self.test_case.assert_element_not_present(
            f"{self.node_xpath}//*[@data-testid='node-menu-handler']",
            by=By.XPATH,
        )

    def assert_node_does_not_contain(self, text: str) -> None:
        self.test_case.assert_element_not_present(
            f"{self.node_xpath}//*[contains(., '{text}')]",
            by=By.XPATH,
        )

    # Node move (move to another document / another position)

    def assert_move_node_action_is_unlocked(self) -> None:
        self.test_case.assert_element_present(
            f"{self.node_xpath}//*[@data-testid='node-move-action']",
            by=By.XPATH,
        )
        self.test_case.assert_element_absent(
            f"{self.node_xpath}//*[@data-testid='node-move-action-disabled']",
            by=By.XPATH,
        )

    def assert_move_node_action_is_locked(self) -> None:
        self.test_case.assert_element_absent(
            f"{self.node_xpath}//*[@data-testid='node-move-action']",
            by=By.XPATH,
        )
        self.test_case.assert_element_present(
            f"{self.node_xpath}//*[@data-testid='node-move-action-disabled']",
            by=By.XPATH,
        )

    def assert_move_node_action_is_locked_with_tooltip(
        self, expected_tooltip: str
    ) -> None:
        self.assert_move_node_action_is_locked()
        disabled_action = self.test_case.driver.find_element(
            By.XPATH,
            f"{self.node_xpath}//*[@data-testid='node-move-action-disabled']",
        )
        assert disabled_action.get_attribute("title") == expected_tooltip
        assert (
            self.test_case.driver.execute_script(
                "return getComputedStyle(arguments[0]).pointerEvents;",
                disabled_action,
            )
            == "auto"
        )

    def do_open_move_node_modal(self) -> "MoveNodeModal":
        from tests.end2end.helpers.components.move_node_modal import (  # noqa: PLC0415
            MoveNodeModal,
        )

        self.test_case.hover_and_click(
            hover_selector=f"{self.node_xpath}",
            click_selector=(
                f"{self.node_xpath}//*[@data-testid='node-move-action']"
            ),
            hover_by=By.XPATH,
            click_by=By.XPATH,
        )
        modal = MoveNodeModal(self.test_case)
        modal.assert_modal()
        return modal

    # Node delete.

    def _get_node_delete_confirm(self) -> Confirm:
        """
        Need to be confirmed. For full confirmed action, use do_delete_node.

        Returns:
            Confirm.
        """
        self.test_case.hover_and_click(
            hover_selector=f"{self.node_xpath}",
            click_selector=(
                f"{self.node_xpath}//*[@data-testid='node-delete-action']"
            ),
            hover_by=By.XPATH,
            click_by=By.XPATH,
        )
        # Confirmation required.
        return Confirm(self.test_case)

    def do_delete_node(self, proceed_with_confirm: bool = True) -> None:
        confirm = self._get_node_delete_confirm()
        confirm.assert_confirm()
        if proceed_with_confirm:
            confirm.do_confirm_action()

    # Node actions.

    def do_open_node_menu(self) -> AddNode_Menu:
        # The document viewport has scroll-behavior: smooth, and
        # hover_and_click() brings an off-screen node into view with
        # scrollIntoViewIfNeeded(). The hover and the menu click then run
        # while the animation still moves the node, so the click can land on
        # another element. Scroll instantly first. This also stops a smooth
        # scroll that a newly inserted form has started.
        self.test_case.sdoc_do_scroll_to_element_by_xpath(self.node_xpath)
        self.test_case.hover_and_click(
            hover_selector=f"{self.node_xpath}",
            click_selector=(
                f"{self.node_xpath}//*[@data-testid='node-menu-handler']"
            ),
            hover_by=By.XPATH,
            click_by=By.XPATH,
        )
        return AddNode_Menu(self.test_case, self.node_xpath)

    # Forms.

    def _do_node_edit(self) -> None:
        """
        Just click on the edit button.
        """
        self.test_case.hover_and_click(
            hover_selector=f"{self.node_xpath}",
            click_selector=(
                f'{self.node_xpath}//*[@data-testid="node-edit-action"]'
            ),
            hover_by=By.XPATH,
            click_by=By.XPATH,
        )

    def do_open_form_edit_requirement(self) -> Form_EditRequirement:
        self._do_node_edit()
        self.test_case.assert_element(
            "//sdoc-form",
            by=By.XPATH,
        )
        return Form_EditRequirement(self.test_case)

    def do_open_form_edit_included_document(self) -> Form_EditIncludedDocument:
        self._do_node_edit()
        return Form_EditIncludedDocument(self.test_case)

    #
    # Title string pattern.
    #
    def create_node_title_string(
        self,
        node_title: str,
        node_level: str = "",
    ) -> str:
        """
        Title pattern: "1.2.3.&nbsp:Title".

        To check in numbered nodes: sections and requirements.

        Args:
            node_title (str): "Title"
            node_level (str, optional): pattern: "1.2.3" (data_level in HTML).
            Defaults to "": then don't check.
        """
        prefix = "" if node_level == "" else f"{node_level}.{NBSP}"
        return f"{prefix}{node_title}"
