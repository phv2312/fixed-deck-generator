from dataclasses import dataclass


@dataclass(frozen=True)
class SlidePage:
    """The HTML page of one slide, or only its tag when the client already has the page."""

    etag: str
    html: str | None
