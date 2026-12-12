from typing import List, Optional

from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.wait import WebDriverWait

from tests.end2end.helpers.components.field_widgets import FieldWidgets


class DrawioWidget(FieldWidgets):  # pylint: disable=invalid-name
    """
    Drive the diagram widget of a multiline form field.

    The widget is the modal with the draw.io editor. In the tests, the editor
    is the test double from tests/end2end/helpers/drawio/fake_drawio.
    """

    MODAL = "//*[@data-testid='drawio-modal']"
    NAME_INPUT = f"{MODAL}//*[@data-testid='drawio-name-input']"
    FILE_NAME = f"{MODAL}//*[@data-testid='drawio-file-name']"
    ERROR = f"{MODAL}//*[@data-testid='drawio-error']"
    LOADING = f"{MODAL}//*[@data-testid='drawio-loading']"
    CLOSE_BUTTON = f"{MODAL}//*[@data-testid='drawio-close']"
    FRAME = "[data-testid='drawio-frame']"

    # Inside the frame of the editor.
    LOADED = "[data-testid='fake-drawio-loaded']"
    CONTENT = "[data-testid='fake-drawio-content']"
    SAVE_BUTTON = "[data-testid='fake-drawio-save']"
    EXIT_BUTTON = "[data-testid='fake-drawio-exit']"

    # Field.

    def assert_highlighted_diagrams(self, count: int) -> None:
        actual = self.test_case.execute_script(
            "return CSS.highlights.get('sdoc-drawio')?.size ?? 0;"
        )
        assert actual == count, f"{actual} != {count}"

    def get_active_diagram_texts(self) -> List[str]:
        return self.test_case.execute_script(
            """
            const highlight = CSS.highlights.get('sdoc-drawio-active');
            return highlight ? [...highlight].map((range) => range.toString()) : [];
            """
        )

    def assert_active_diagram(self, path: Optional[str]) -> None:
        """
        Assert which reference has the stronger highlight.

        `path` is the path of the reference with the stronger highlight, or
        None if no reference has it.
        """
        texts = self.get_active_diagram_texts()
        if path is None:
            assert texts == [], texts
        else:
            assert len(texts) == 1, texts
            assert path in texts[0], texts

    def wait_for_active_diagram(self, path: str, timeout: float = 5) -> None:
        """
        Wait until the browser reports the caret move.

        The browser reports the move with a delay (selectionchange).
        """
        WebDriverWait(self.test_case.driver, timeout).until(
            lambda _: any(
                path in text_ for text_ in self.get_active_diagram_texts()
            )
        )

    def assert_edit_button_title(self, title: str) -> None:
        """
        "Edit diagram" for a diagram, "Draw on image" for an ordinary image.
        """
        self.test_case.assert_element(
            f"{self.button_xpath}[@data-mode='edit'][@title='{title}']",
            by=By.XPATH,
        )

    def do_open_editor_for_diagram_after(self, text: str) -> None:
        self.do_place_caret_after(text)
        self.assert_button("edit")
        self.test_case.click_xpath(self.button_xpath)
        self.assert_modal_open()

    def do_open_editor_for_new_diagram(self) -> None:
        self.do_open_insert_menu()
        self.do_choose_insert_item("drawio")
        self.assert_modal_open()

    def assert_modal_open(self) -> None:
        self.test_case.assert_element(self.MODAL, by=By.XPATH)
        # The loading message goes away when the editor is ready.
        self.test_case.assert_element_absent(self.LOADING, by=By.XPATH)

    def assert_modal_closed(self) -> None:
        self.test_case.assert_element_absent(self.MODAL, by=By.XPATH)

    def assert_name(self, name: str) -> None:
        value = self.test_case.get_attribute(
            self.NAME_INPUT, "value", by=By.XPATH
        )
        assert value == name, f"{value!r} != {name!r}"

    def assert_file_name(self, name: str) -> None:
        self.test_case.assert_exact_text(name, self.FILE_NAME, by=By.XPATH)

    def do_type_name(self, name: str) -> None:
        self.test_case.type(self.NAME_INPUT, name, by=By.XPATH)

    def do_press_escape_in_name(self) -> None:
        self.test_case.click_xpath(self.NAME_INPUT)
        ActionChains(self.test_case.driver).send_keys(Keys.ESCAPE).perform()

    def assert_error(self, text: str) -> None:
        self.test_case.assert_text(text, self.ERROR, by=By.XPATH)

    def do_close(self) -> None:
        self.test_case.click_xpath(self.CLOSE_BUTTON)
        self.assert_modal_closed()

    # Editor.

    def assert_loaded_diagram(self, text: str) -> None:
        """
        `text` is the file that the editor got, or "NEW DIAGRAM".
        """
        with self.test_case.frame_switch(self.FRAME):
            self.test_case.assert_exact_text(text, self.LOADED)

    def assert_loaded_diagram_contains(self, texts: List[str]) -> None:
        with self.test_case.frame_switch(self.FRAME):
            for text_ in texts:
                self.test_case.assert_text(text_, self.LOADED)

    def do_draw_and_save(self, content: str) -> None:
        """
        Draw the content and save the diagram.

        The test double exports `<svg content="...">` and `PNG ...`.
        """
        with self.test_case.frame_switch(self.FRAME):
            self.test_case.type(self.CONTENT, content)
            self.test_case.click(self.SAVE_BUTTON)

    def do_exit_editor(self) -> None:
        with self.test_case.frame_switch(self.FRAME):
            self.test_case.click(self.EXIT_BUTTON)
        self.assert_modal_closed()
