import re
from html import escape, unescape

# The shape of ``SlidePlaceholder.html``. A slide with anything more is not a stand-in.
_PLACEHOLDER = re.compile(
    r'<section class="slide"><div class="t">([^<]*)</div>'
    r'<div class="take soft">([^<]*)</div></section>'
)


class SlidePlaceholder:
    """A plain slide for a plan slide that the writer could not make, or that a user adds."""

    @staticmethod
    def html(title: str, takeaway: str = "") -> str:
        """The ``<section>`` with ``title`` and ``takeaway``. Both are escaped."""
        return (
            '<section class="slide">'
            f'<div class="t">{escape(title)}</div>'
            f'<div class="take soft">{escape(takeaway)}</div>'
            "</section>"
        )

    @staticmethod
    def matches(html: str, title: str, takeaway: str) -> bool:
        """Whether ``html`` is still the stand-in of ``title``: an edit of a text ends that."""
        found = _PLACEHOLDER.fullmatch(html)
        # A browser escapes less than ``escape``, so the texts are compared, not the HTML.
        return found is not None and [unescape(t) for t in found.groups()] == [title, takeaway]
