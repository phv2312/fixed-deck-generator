from dataclasses import dataclass

from markupsafe import Markup


@dataclass(frozen=True, slots=True)
class GalleryFrame:
    """One theme render of a slide. ``html`` is trusted slide markup, so it is not escaped."""

    theme: str
    html: Markup


@dataclass(frozen=True, slots=True)
class GalleryCard:
    family: str
    type: str
    number: int
    label: str
    title: str
    search: str
    frames: tuple[GalleryFrame, ...]


@dataclass(frozen=True, slots=True)
class GalleryType:
    name: str
    count: int


@dataclass(frozen=True, slots=True)
class GalleryFamily:
    name: str
    count: int
    types: tuple[GalleryType, ...]


@dataclass(frozen=True, slots=True)
class GalleryPage:
    """Everything the gallery template needs. ``font`` is a trusted CSS font stack."""

    width: int
    height: int
    font: Markup
    total: int
    families: tuple[GalleryFamily, ...]
    cards: tuple[GalleryCard, ...]
