from typing import TYPE_CHECKING

from selenium.webdriver.common.by import By
from seleniumbase import BaseCase

from tests.end2end.helpers.components.modal import Modal
from tests.end2end.helpers.components.node.node import Node
from tests.end2end.helpers.screens.document.form_edit_requirement import (
    Form_EditRequirement,
)

if TYPE_CHECKING:
    from tests.end2end.helpers.screens.document.screen_document import (
        Screen_Document,
    )


class Requirement(Node):  # pylint: disable=invalid-name
    def __init__(
        self, *, test_case: BaseCase, node_xpath: str, node_order: int = 1
    ) -> None:
        assert isinstance(test_case, BaseCase)
        assert isinstance(node_xpath, str)
        assert isinstance(node_order, int)
        super().__init__(test_case, node_xpath=node_xpath)
        self.node_order: int = node_order

    @staticmethod
    def with_node(test_case: BaseCase, node_order: int = 1) -> "Requirement":
        assert isinstance(test_case, BaseCase)
        assert isinstance(node_order, int)

        xpath = f"(//sdoc-node[@data-testid='node-requirement'])[{node_order}]"

        return Requirement(
            test_case=test_case, node_xpath=xpath, node_order=node_order
        )

    @staticmethod
    def without_node(test_case: BaseCase, node_order: int = 1) -> "Requirement":
        assert isinstance(test_case, BaseCase)
        assert isinstance(node_order, int)

        xpath = f"(//sdoc-node-content)[{node_order}]"

        return Requirement(
            test_case=test_case, node_xpath=xpath, node_order=node_order
        )

    # Specific methods.

    def assert_is_requirement(self) -> None:
        self.test_case.assert_element(
            f"{self.node_xpath}",
            by=By.XPATH,
        )

    #
    # Requirement style.
    #
    def assert_requirement_style_simple(self) -> None:
        """
        Make sure that the normal (not table-based) requirement
        is rendered.
        """
        self.test_case.assert_element(
            f"{self.node_xpath}"
            '//sdoc-node-content[@data-testid="requirement-style-simple"]',
            by=By.XPATH,
        )

    def assert_requirement_style_table(self) -> None:
        """
        Make sure that the table-based requirement is rendered.
        """
        self.test_case.assert_element(
            f"{self.node_xpath}"
            '//sdoc-node-content[@data-testid="requirement-style-table"]',
            by=By.XPATH,
        )

    # Requirement named fields.

    def assert_requirement_title(
        self,
        node_title: str,
        node_level: str = "",
    ) -> None:
        title = super().create_node_title_string(node_title, node_level)
        self.test_case.assert_element(
            f"{self.node_xpath}"
            f"//sdoc-node-title//*[contains(text(), '{title}')]",
            by=By.XPATH,
        )

    def assert_requirement_has_mid(self) -> None:
        """
        Use it with full requirement. <sdoc-node-field ...>
        """
        self.test_case.assert_element(
            f"{self.node_xpath}//sdoc-node-field[@data-field-label='MID']",
            by=By.XPATH,
        )

    def assert_requirement_has_no_uid(self) -> None:
        """
        Use it with full requirement. <sdoc-node-field ...>
        """
        self.test_case.assert_element_not_present(
            f"{self.node_xpath}//sdoc-node-field[@data-field-label='UID']",
            by=By.XPATH,
        )

    def assert_field_contains(
        self,
        field_name: str,
        field_value: str,
    ) -> None:
        self.test_case.assert_element(
            f"{self.node_xpath}"
            f"//sdoc-node-field[@data-field-label='{field_name}']"
            f"//*[contains(text(), '{field_value}')]",
            by=By.XPATH,
        )

    def assert_requirement_uid_contains(
        self,
        uid: str,
    ) -> None:
        """
        Use it with full requirement. <sdoc-node-field ...>
        """
        self.test_case.assert_element(
            f"{self.node_xpath}"
            "//sdoc-node-field[@data-field-label='UID']"
            f"//*[contains(text(), '{uid}')]",
            by=By.XPATH,
        )

    def assert_requirement_uid(
        self,
        uid: str,
    ) -> None:
        """
        Use it on card. <sdoc-node-uid>
        """
        self.test_case.assert_element(
            f"{self.node_xpath}//sdoc-node-uid//*[contains(., '{uid}')]",
            by=By.XPATH,
        )

    def assert_requirement_statement_contains(
        self,
        text: str,
    ) -> None:
        self.test_case.assert_element(
            f"{self.node_xpath}"
            "//sdoc-node-field[@data-field-label='statement']"
            f"//*[contains(., '{text}')]",
            by=By.XPATH,
        )

    def assert_requirement_statement_contains_count(
        self,
        text: str,
        count: int,
    ) -> None:
        xpath = (
            f"{self.node_xpath}"
            "//sdoc-node-field[@data-field-label='statement']"
            f"//*[normalize-space(.) = '{text}']"
        )
        elements = self.test_case.find_elements(xpath, by=By.XPATH)
        actual = len(elements)
        assert actual == count, (
            f"Expected statement to contain '{text}' exactly {count} time(s), "
            f"but found {actual}."
        )

    def assert_requirement_rationale_contains(
        self,
        text: str,
    ) -> None:
        self.test_case.assert_element(
            f"{self.node_xpath}"
            "//sdoc-node-field[@data-field-label='rationale']"
            f"//*[contains(., '{text}')]",
            by=By.XPATH,
        )

    def assert_requirement_has_child_relation(
        self,
        child_uid: str,
    ) -> None:
        self.test_case.assert_element(
            f"{self.node_xpath}"
            "//sdoc-node-field[@data-field-label='child relations']"
            f"[contains(., '{child_uid}')]",
            by=By.XPATH,
        )

    def assert_requirement_has_parent_relation(
        self,
        parent_uid: str,
    ) -> None:
        self.test_case.assert_element(
            f"{self.node_xpath}"
            "//sdoc-node-field[@data-field-label='parent relations']"
            f"[contains(., '{parent_uid}')]",
            by=By.XPATH,
        )

    def assert_requirement_has_not_child_relation(
        self,
        child_uid: str,
    ) -> None:
        self.test_case.assert_element_not_present(
            f"{self.node_xpath}"
            "//sdoc-node-field[@data-field-label='child relations']"
            f"[contains(., '{child_uid}')]",
            by=By.XPATH,
        )

    def assert_requirement_has_not_parent_relation(
        self,
        parent_uid: str,
    ) -> None:
        self.test_case.assert_element_not_present(
            f"{self.node_xpath}"
            "//sdoc-node-field[@data-field-label='parent relations']"
            f"[contains(., '{parent_uid}')]",
            by=By.XPATH,
        )

    def do_click_on_parent_relation_link(self, parent_uid: str) -> None:
        self.test_case.click_xpath(
            f"{self.node_xpath}"
            "//sdoc-node-field[@data-field-label='parent relations']"
            "//a[contains(@class, 'requirement__link-parent')]"
            f"[contains(., '{parent_uid}')]"
        )

    # Clone.

    def do_clone_requirement(self) -> Form_EditRequirement:
        self.test_case.hover_and_click(
            hover_selector=f"{self.node_xpath}",
            click_selector=(
                f"{self.node_xpath}//*[@data-testid='node-clone-action']"
            ),
            hover_by=By.XPATH,
            click_by=By.XPATH,
        )
        return Form_EditRequirement(self.test_case)

    # In CARD view:

    # Modal

    def _hover_and_click_to_open_modal_requirement(self) -> None:
        self.test_case.hover_and_click(
            hover_selector=f"{self.node_xpath}",
            click_selector=(
                f"{self.node_xpath}//*[@data-testid='node-show-more-action']"
            ),
            hover_by=By.XPATH,
            click_by=By.XPATH,
        )

    def do_open_modal_requirement(self) -> Modal:
        modal = Modal(self.test_case)
        modal.assert_not_modal()
        self._hover_and_click_to_open_modal_requirement()
        modal.assert_modal()
        modal.assert_in_modal("//sdoc-node-content")
        return modal

    def do_go_to_this_requirement_in_document_view(self) -> "Screen_Document":
        self.test_case.hover_and_click(
            hover_selector=f"{self.node_xpath}",
            click_selector=(
                f"{self.node_xpath}"
                "//*[@data-testid='requirement-find-in-document']"
            ),
            hover_by=By.XPATH,
            click_by=By.XPATH,
        )
        from tests.end2end.helpers.screens.document.screen_document import (  # noqa: PLC0415
            Screen_Document,
        )

        return Screen_Document(self.test_case)

    def do_copy_anchor_to_buffer(self) -> None:
        # The button only appears on a real CSS :hover, so the hover target
        # must already be on-screen: ActionChains moves the mouse to the
        # element's current on-page position, it does not scroll for us, and
        # a prior step in the same test may have scrolled it out of view.
        self.test_case.sdoc_do_scroll_to_element_by_xpath(self.node_xpath)
        self.test_case.hover_and_click(
            hover_selector=f"{self.node_xpath}",
            click_selector=(
                f'{self.node_xpath}//*[@data-testid="section-anchor-button"]'
            ),
            hover_by=By.XPATH,
            click_by=By.XPATH,
        )

    def do_copy_rst_anchor_to_buffer(self, anchor_uid: str) -> None:
        # See do_copy_anchor_to_buffer: the hover target must be on-screen
        # before hovering, not just present in the DOM.
        self.test_case.sdoc_do_scroll_to_element_by_xpath(self.node_xpath)
        self.test_case.hover_and_click(
            hover_selector=f"{self.node_xpath}",
            click_selector=(
                f'//sdoc-anchor[@data-uid="{anchor_uid}"]'
                '//*[@data-testid="section-anchor-button"]'
            ),
            hover_by=By.XPATH,
            click_by=By.XPATH,
        )

    def do_copy_field_content_to_buffer(
        self, field_label: str = "statement"
    ) -> None:
        field_xpath = (
            f"{self.node_xpath}"
            f'//sdoc-node-field[@data-field-label="{field_label}"]'
            "//sdoc-field"
        )
        # See do_copy_anchor_to_buffer: the hover target must be on-screen
        # before hovering, not just present in the DOM.
        self.test_case.sdoc_do_scroll_to_element_by_xpath(field_xpath)
        self.test_case.hover_and_click(
            hover_selector=field_xpath,
            click_selector=(
                f"{self.node_xpath}"
                f'//sdoc-node-field[@data-field-label="{field_label}"]'
                "//div[contains(@class,'copy_to_clipboard-button')]"
            ),
            hover_by=By.XPATH,
            click_by=By.XPATH,
        )

    def do_copy_stable_link_to_buffer(self) -> None:
        # See do_copy_anchor_to_buffer: the hover target must be on-screen
        # before hovering, not just present in the DOM.
        self.test_case.sdoc_do_scroll_to_element_by_xpath(self.node_xpath)
        self.test_case.hover_and_click(
            hover_selector=f"{self.node_xpath}",
            click_selector=(
                f"{self.node_xpath}"
                "//*[contains(@class,'copy_stable_link-button')]"
            ),
            hover_by=By.XPATH,
            click_by=By.XPATH,
        )

    def _assert_action_is_locked(self, testid: str) -> None:
        """
        Verify the action identified by testid is locked.
        """
        self.test_case.assert_element_absent(
            f"{self.node_xpath}//sdoc-node-controls//*[@data-testid='{testid}']",
            by=By.XPATH,
        )
        action_btn_class = self.test_case.get_attribute(
            f"{self.node_xpath}//sdoc-node-controls//*[@data-testid='{testid}-disabled']",
            "class",
            by=By.XPATH,
        )
        assert "action_button--disabled" in action_btn_class

    def _assert_action_is_unlocked(self, testid: str) -> None:
        """
        Verify the action identified by testid is unlocked.
        """
        self.test_case.assert_element_present(
            f"{self.node_xpath}//sdoc-node-controls//*[@data-testid='{testid}']",
            by=By.XPATH,
        )
        self.test_case.assert_element_absent(
            f"{self.node_xpath}//sdoc-node-controls//*[@data-testid='{testid}-disabled']",
            by=By.XPATH,
        )

    def assert_add_action_is_locked(self) -> None:
        self._assert_action_is_locked("node-menu-handler")

    def assert_add_action_is_unlocked(self) -> None:
        self._assert_action_is_unlocked("node-menu-handler")

    def assert_edit_node_action_is_locked(self) -> None:
        self._assert_action_is_locked("node-edit-action")

    def assert_edit_node_action_is_unlocked(self) -> None:
        self._assert_action_is_unlocked("node-edit-action")

    def assert_clone_node_action_is_locked(self) -> None:
        self._assert_action_is_locked("node-clone-action")

    def assert_clone_node_action_is_unlocked(self) -> None:
        self._assert_action_is_unlocked("node-clone-action")

    def assert_delete_node_action_is_locked(self) -> None:
        self._assert_action_is_locked("node-delete-action")

    def assert_delete_node_action_is_unlocked(self) -> None:
        self._assert_action_is_unlocked("node-delete-action")
