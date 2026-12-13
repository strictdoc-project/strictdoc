from html import escape

from markupsafe import Markup


class HTMLFragmentWriter:
    @staticmethod
    def write(text_fragment: str) -> Markup:
        # An HTML field contains HTML on purpose.
        return Markup(text_fragment)  # noqa: S704

    @staticmethod
    def write_anchor_link(title: str, href: str, with_icon: bool = True) -> str:
        """
        Write the HTML of a link to a node.

        The title is plain text, for example the title of the linked node, so
        the function escapes the title and the href, like the Markdown writer
        does. A title such as "A <B> C" then shows as text and does not break
        the HTML of the link.
        """
        icon = "🔗&nbsp;" if with_icon else ""
        return f'<a href="{escape(href, quote=True)}">{icon}{escape(title)}</a>'
