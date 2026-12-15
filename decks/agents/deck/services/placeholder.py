from html import escape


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
