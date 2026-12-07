from typing import ClassVar, Set


class SDocMarkup:
    RST = "RST"
    HTML = "HTML"
    TEXT = "Text"
    MARKDOWN = "Markdown"

    ALL: ClassVar[Set[str]] = {RST, HTML, TEXT, MARKDOWN}
