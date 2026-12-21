import re
from collections.abc import Mapping
from html import unescape
from typing import Literal, Self

from pydantic import BaseModel, Field

from decks.slides.exceptions import SlideParseError

type Severity = Literal["error", "warning"]

_FENCE = re.compile(r"^```[a-zA-Z]*\s*|\s*```$")
_SECTION = re.compile(r"<section\b[^>]*>.*</section>", re.DOTALL | re.IGNORECASE)
_SECTION_END = re.compile(r"</section>\s*$", re.IGNORECASE)
_META = re.compile(r"<meta\b", re.IGNORECASE)
_TAKEAWAY = re.compile(r'<div class="take\b[^"]*">(.*?)</div>', re.DOTALL)
_TAG = re.compile(r"<[^>]+>")
_PAGE_NUMBER = re.compile(r'<div class="pn">[^<]*</div>')
_ASSET_SRC = re.compile(r"""src=(["'])assets/([A-Za-z0-9_.-]+)\1""")


class Issue(BaseModel):
    """One problem that a check found in a slide."""

    code: str
    message: str
    severity: Severity = "error"

    @property
    def is_error(self) -> bool:
        return self.severity == "error"


class SlideHtml(BaseModel):
    """The one ``<section class="slide">`` element that holds a slide."""

    text: str = Field(description="The HTML of the slide, from <section> to </section>.")

    @classmethod
    def parse(cls, reply: str) -> Self:
        """Cut the section out of a model reply. A code fence or a sentence around it is dropped."""
        found = _SECTION.search(_FENCE.sub("", reply.strip()))
        if found is None:
            raise SlideParseError
        return cls(text=found.group(0))

    @property
    def asset_names(self) -> set[str]:
        """The file names of the project pictures that the slide shows."""
        return {found.group(2) for found in _ASSET_SRC.finditer(self.text)}

    @property
    def takeaway(self) -> str:
        """The text of the takeaway bar, or an empty text."""
        found = _TAKEAWAY.search(self.text)
        return unescape(_TAG.sub("", found.group(1))).strip() if found else ""

    def with_page_number(self, number: int) -> str:
        """The section with the page number box before its closing tag."""
        return _SECTION_END.sub(f'<div class="pn">{number}</div></section>', self.text)

    def without_meta(self) -> Self:
        """The slide with its ``<meta>`` tags renamed: a refresh tag would leave the page."""
        return self.model_copy(update={"text": _META.sub("<x-meta", self.text)})

    def without_page_number(self) -> Self:
        """The slide without the page number box that a page adds, so that it is never saved."""
        return self.model_copy(update={"text": _PAGE_NUMBER.sub("", self.text)})

    def with_images(self, uris: dict[str, str]) -> Self:
        """The slide with each ``assets/<name>`` source replaced by its data URI."""
        text = _ASSET_SRC.sub(
            lambda m: f'src="{uris[m.group(2)]}"' if m.group(2) in uris else m.group(0), self.text
        )
        return self.model_copy(update={"text": text})

    def with_asset_names(self, uris: Mapping[str, str]) -> Self:
        """The slide with each data URI of a project picture put back as ``assets/<name>``.

        The editor shows a page where ``with_images`` has put the data URIs, and it sends back
        the HTML of that page. The server stores the short form.
        """
        text = self.text
        for name, uri in uris.items():
            text = text.replace(f'src="{uri}"', f'src="assets/{name}"')
        return self.model_copy(update={"text": text})
