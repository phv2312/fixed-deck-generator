from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, TemplateError, select_autoescape

from decks.visuals.exceptions import PageTemplateError

TEMPLATE_DIR = Path(__file__).parent / "templates"


class PageTemplates:
    def __init__(self, directory: Path = TEMPLATE_DIR) -> None:
        self._env = Environment(
            loader=FileSystemLoader(directory),
            undefined=StrictUndefined,
            trim_blocks=True,
            lstrip_blocks=True,
            autoescape=select_autoescape(("html.j2",), default_for_string=False),
        )

    def render(self, name: str, /, **context: object) -> str:
        try:
            return self._env.get_template(name).render(**context)
        except TemplateError as error:
            raise PageTemplateError(name, str(error)) from error
