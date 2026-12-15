import re
from html.parser import HTMLParser

from decks.slides.canvas import CANVAS_H, CANVAS_W, MIN_FONT
from decks.slides.models import Issue, Severity, SlideHtml

FORBIDDEN_TAGS = frozenset(
    {"script", "style", "link", "meta", "iframe", "object", "embed", "form", "input", "button"}
)
COLOR_LITERAL = re.compile(r"#[0-9a-fA-F]{3,8}\b|\b(?:rgb|rgba|hsl|hsla)\s*\(", re.IGNORECASE)
EXTERNAL_URL = re.compile(r"(?:https?:)?//|javascript:|@import", re.IGNORECASE)
PROJECT_IMAGE = re.compile(r"^(?:assets/[A-Za-z0-9_.-]+|data:image/)")
FONT_SIZE = re.compile(r"font-size\s*:\s*(\d+(?:\.\d+)?)px")
ELEMENT_REF = re.compile(r"url\(\s*#[^)]*\)")  # url(#arrow) names an id, not a color
MOVE_TO = re.compile(r"[Mm]")
SLIDE_ROOT = re.compile(r"\bslide\b")
BOX = {
    name: re.compile(rf"(?:^|;)\s*{name}\s*:\s*(-?\d+(?:\.\d+)?)px")
    for name in ("left", "top", "width", "height")
}


class _Scanner(HTMLParser):
    """Collect the facts that the rules check: tags, attributes and the nesting of ``svg``."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.issues: list[Issue] = []
        self.ids: list[str] = []
        self.classes: set[str] = set()
        self.root_class = ""
        self._svg_depth = 0

    def _add(self, code: str, message: str, severity: Severity = "error") -> None:
        issue = Issue(code=code, message=message, severity=severity)
        if issue not in self.issues:
            self.issues.append(issue)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {k: v or "" for k, v in attrs}
        if not self.root_class and tag == "section":
            self.root_class = values.get("class", "")
        self.classes.update(values.get("class", "").split())
        if "id" in values:
            self.ids.append(values["id"])
        self._check_tag(tag, values)
        for name, value in values.items():
            self._check_attribute(name, value)
        if "abs" in values.get("class", "").split():
            self._check_box(values.get("style", ""))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag == "svg":
            self._svg_depth -= 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "svg" and self._svg_depth:
            self._svg_depth -= 1

    def _check_tag(self, tag: str, values: dict[str, str]) -> None:
        if tag in FORBIDDEN_TAGS or tag == "foreignobject":
            self._add("forbidden-tag", f"<{tag}> is not allowed: the page has the styles")
        if tag == "svg":
            self._svg_depth += 1
        if tag in ("text", "tspan") and self._svg_depth:
            self._add(
                "svg-text", "text inside <svg>: put the label in an HTML box over the drawing"
            )
        if tag == "img" and not PROJECT_IMAGE.match(values.get("src", "")):
            self._add("forbidden-tag", "<img> may only show a project picture (assets/<name>)")
        marks = "marker-end" in values or "marker-start" in values
        if tag == "path" and marks and len(MOVE_TO.findall(values.get("d", ""))) > 1:
            self._add(
                "marker-on-subpaths",
                "a <path> with several moves (M) gets an arrowhead only at its very end: "
                "draw one <path> per arrow",
            )

    def _check_attribute(self, name: str, value: str) -> None:
        if name.startswith("on"):
            self._add("event-attribute", f"the attribute {name} is not allowed")
        if name in ("href", "xlink:href") and EXTERNAL_URL.search(value):
            self._add("external-url", f"{name}={value[:40]!r} points outside the slide")
        if name == "src" and EXTERNAL_URL.search(value):
            self._add("external-url", f"src={value[:40]!r} points outside the slide")
        if name == "style" and EXTERNAL_URL.search(value):
            self._add("external-url", "style loads something from outside the slide")
        if name != "id" and COLOR_LITERAL.search(ELEMENT_REF.sub("", value)):
            self._add(
                "color-literal", f"{name}={value[:50]!r} holds a color value: use var(--token)"
            )
        if name == "style":
            for size in FONT_SIZE.findall(value):
                if float(size) < MIN_FONT:
                    self._add("font-too-small", f"font-size {size}px is below {MIN_FONT}px")

    def _check_box(self, style: str) -> None:
        box = {k: float(m.group(1)) for k, p in BOX.items() if (m := p.search(style))}
        if "left" in box and "width" in box and box["left"] + box["width"] > CANVAS_W:
            self._add("out-of-canvas", f"a box ends at x={box['left'] + box['width']:g}")
        if "top" in box and "height" in box and box["top"] + box["height"] > CANVAS_H:
            self._add("out-of-canvas", f"a box ends at y={box['top'] + box['height']:g}")


class SlideValidator:
    """The static rules of the slide contract. They need no browser."""

    def check(self, slide: SlideHtml) -> list[Issue]:
        scanner = _Scanner()
        scanner.feed(slide.text)
        scanner.close()
        issues = list(scanner.issues)
        if not SLIDE_ROOT.search(scanner.root_class):
            issues.append(Issue(code="root", message='the root must be <section class="slide">'))
        if len(re.findall(r"<section\b", slide.text, re.IGNORECASE)) != 1:
            issues.append(Issue(code="root", message="return exactly one <section>"))
        if len(scanner.ids) != len(set(scanner.ids)):
            issues.append(Issue(code="duplicate-id", message="an id is used twice in the slide"))
        return issues + self._frame_issues(scanner)

    @staticmethod
    def _frame_issues(scanner: _Scanner) -> list[Issue]:
        framed = not {"tint", "dark"} & set(scanner.root_class.split())
        issues: list[Issue] = []
        if framed and "t" not in scanner.classes:
            issues.append(Issue(code="no-title", message='a framed slide needs <div class="t">'))
        if framed and "take" not in scanner.classes:
            issues.append(
                Issue(code="no-takeaway", message='a framed slide needs <div class="take">')
            )
        if not framed and "take" in scanner.classes:
            issues.append(
                Issue(code="takeaway-on-cover", message="a tint or dark slide has no takeaway")
            )
        return issues
