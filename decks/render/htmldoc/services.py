import base64
import mimetypes
from collections.abc import Mapping
from html import escape
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from decks.design import LINE_HEIGHT, MONO_FONT, TYPE
from decks.models.elements import BULLET, Group, Image, Line, Polygon, Shape, Table, Text
from decks.models.slides import Deck, Slide
from decks.render.base import DeckRenderer

from .models import HtmlPageStyle

TEMPLATE_DIR = Path(__file__).parent / "templates"


def img_src(src: str, *, read_files: bool = True) -> str:
    if src.startswith(("http://", "https://", "data:")) or not read_files:
        return src
    path = Path(src)
    if not path.is_file():
        return src
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}"


class HtmlRenderer(DeckRenderer[str]):
    def __init__(
        self,
        deck: Deck,
        style: HtmlPageStyle | None = None,
        *,
        images: Mapping[str, str] | None = None,
        read_files: bool = True,
    ) -> None:
        """Set ``read_files`` to false when the ``src`` of a picture is not trusted."""
        super().__init__(deck)
        self._images = images or {}
        self._read_files = read_files
        self.style = style or HtmlPageStyle()
        self._env = self._make_environment()

    def document(self) -> str:
        return self._render("page", slides="".join(self.slides()))

    def slide_document(self, index: int) -> str:
        slide = self.deck.slides[index]
        return self._render(
            "page", slides=self.slide(slide, [self.element(e) for e in slide.elements], index + 1)
        )

    def text_body(self, text: str) -> str:
        return self._render("text_body", text=text, has_bullets=BULLET in text)

    def text(self, e: Text) -> str:
        return self._render("text", e=e, body=self.text_body(e.text))

    def shape(self, e: Shape) -> str:
        return self._render("shape", e=e)

    def line(self, e: Line) -> str:
        marker_id = f"ah{abs(hash((e.x1, e.y1, e.x2, e.y2)))}"
        return self._render("line", e=e, marker_id=marker_id)

    def polygon(self, e: Polygon) -> str:
        return self._render("polygon", e=e)

    def image(self, e: Image) -> str:
        src = self._images.get(e.src, e.src)
        return self._render("image", e=e, src=img_src(src, read_files=self._read_files))

    def table(self, e: Table) -> str:
        return self._render("table", e=e, caption_size=TYPE["caption"])

    def group(self, e: Group, children: list[str]) -> str:
        return self._render("group", e=e, children=children)

    def slide(self, slide: Slide, parts: list[str], number: int) -> str:
        return self._render("slide", slide=slide, parts=parts, number=number)

    def _render(self, name: str, **context: object) -> str:
        template = self._env.get_template(f"{name}.html.j2")
        return template.render(
            deck=self.deck,
            page=self.style,
            color=self._color,
            mono_font=MONO_FONT,
            line_height=LINE_HEIGHT,
            bullet=BULLET,
            **context,
        )

    def _color(self, value: str | None) -> str:
        if value is None:
            return self.style.no_color
        return self.deck.palette.get(value, value)

    @staticmethod
    def _make_environment() -> Environment:
        env = Environment(
            loader=FileSystemLoader(TEMPLATE_DIR),
            undefined=StrictUndefined,
            trim_blocks=True,
            lstrip_blocks=True,
            autoescape=False,
        )
        env.filters["esc"] = escape
        env.filters["g"] = HtmlRenderer._number
        env.filters["inline"] = HtmlRenderer._inline
        return env

    @staticmethod
    def _number(value: float) -> str:
        return f"{value:g}"

    @staticmethod
    def _inline(value: str) -> str:
        return "".join(line.strip() for line in value.splitlines())
