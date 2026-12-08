from dataclasses import dataclass, fields
from typing import ClassVar


@dataclass
class RenderError(Exception):
    TEMPLATE: ClassVar[str] = "render error"

    def __str__(self) -> str:
        return self.TEMPLATE.format(**{f.name: getattr(self, f.name) for f in fields(self)})


@dataclass
class UnsupportedElementError(RenderError):
    TEMPLATE = "unsupported element type: {element_type}"
    element_type: str


@dataclass
class GalleryTemplateError(RenderError):
    TEMPLATE = "gallery template {name} failed: {detail}"
    name: str
    detail: str
