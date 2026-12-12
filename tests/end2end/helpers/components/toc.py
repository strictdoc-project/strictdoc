from selenium.webdriver.common.by import By
from seleniumbase import BaseCase


class TOC:  # pylint: disable=invalid-name
    """
    Table of contents.
    """

    def __init__(self, test_case: BaseCase) -> None:
        assert isinstance(test_case, BaseCase)
        self.test_case: BaseCase = test_case

    # Base actions.

    def assert_is_toc(self) -> None:
        self.assert_toc_handler()
        self.assert_toc_panel()

    def assert_toc_panel(self) -> None:
        self.test_case.assert_element(
            '//*[@data-testid="toc-bar"]',
            by=By.XPATH,
        )
        self.test_case.assert_element_present(
            '//*[@data-testid="toc-list"]',
            by=By.XPATH,
        )

    def assert_toc_handler(self) -> None:
        self.test_case.assert_element(
            "//*[@data-testid='toc-handler-button']",
            by=By.XPATH,
        )

    def assert_toc_opened(self) -> None:
        # Toc bar has attribute.
        self.test_case.assert_element(
            '//*[@data-testid="toc-bar"][@data-state="open"]',
            by=By.XPATH,
        )
        # Toc is visible.
        self.test_case.assert_element_visible(
            '//*[@data-testid="toc-list"]',
            by=By.XPATH,
        )

    def assert_toc_closed(self) -> None:
        # Toc bar has attribute.
        self.test_case.assert_element(
            '//*[@data-testid="toc-bar"][@data-state="closed"]',
            by=By.XPATH,
        )
        # Toc is hidden.
        self.test_case.assert_element_not_visible(
            '//*[@data-testid="toc-list"]',
            by=By.XPATH,
        )

    def do_toggle_toc(self) -> None:
        self.test_case.click_xpath("//*[@data-testid='toc-handler-button']")

    def assert_toc_contains(self, string: str) -> None:
        """
        Assert the TOC contains the string, visible or hidden.
        """
        self.test_case.assert_element_present(
            f"//*[@data-testid='toc-list']//*[contains(., '{string}')]",
            by=By.XPATH,
        )

    def assert_toc_contains_not(self, string: str) -> None:
        """
        Assert the TOC does not contain the string, visible or hidden.
        """
        self.test_case.assert_element_not_present(
            f"//*[@data-testid='toc-list']//*[contains(., '{string}')]",
            by=By.XPATH,
        )

    # TOC links/anchors.

    def do_toc_go_to_anchor(self, anchor: str) -> None:
        self.test_case.click_xpath(
            f"//*[@data-testid='toc-list']//a[@href='#{anchor}']"
        )

    def assert_toc_link_has_attribute(
        self, anchor: str, attribute: str
    ) -> None:
        # Toc link has attribute.
        self.test_case.assert_element(
            f"//*[@data-testid='toc-list']//a[@href='#{anchor}'][@{attribute}]",
            by=By.XPATH,
        )

    def assert_toc_link_has_not_attribute(
        self, anchor: str, attribute: str
    ) -> None:
        # Toc link has not attribute.
        self.test_case.assert_element(
            f"//*[@data-testid='toc-list']//a[@href='#{anchor}'][not(@{attribute})]",
            by=By.XPATH,
        )
