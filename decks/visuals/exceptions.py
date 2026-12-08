from dataclasses import dataclass, fields
from typing import ClassVar


@dataclass
class VisualError(Exception):
    TEMPLATE: ClassVar[str] = "visual error"

    def __str__(self) -> str:
        return self.TEMPLATE.format(**{f.name: getattr(self, f.name) for f in fields(self)})


@dataclass
class ChromeNotFoundError(VisualError):
    TEMPLATE = "Chrome or Chromium is not installed"


@dataclass
class ChromeFailedError(VisualError):
    TEMPLATE = "Chrome failed during {step}: {detail}"
    step: str
    detail: str


@dataclass
class ChromeTimeoutError(VisualError):
    TEMPLATE = "Chrome did not end in {seconds} seconds during {step}"
    step: str
    seconds: float


@dataclass
class AssetPathError(VisualError):
    TEMPLATE = "{path} is not an asset path; use a path of a project picture"
    path: str


@dataclass
class AssetMissingError(VisualError):
    TEMPLATE = "asset {path} does not exist"
    path: str


@dataclass
class PageTemplateError(VisualError):
    TEMPLATE = "page template {name} failed: {detail}"
    name: str
    detail: str
