import re
from html import escape

# The exact shape of ``SlidePlaceholder.html``. A slide with anything more is not a stand-in.
_PLACEHOLDER = re.compile(
    r'<section class="slide"><div class="t">[^<]*</div><div class="take soft">[^<]*</div></section>'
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
    def matches(html: str) -> bool:
        """Whether ``html`` is still a stand-in. A text that was edited keeps the shape."""
        return _PLACEHOLDER.fullmatch(html) is not None
