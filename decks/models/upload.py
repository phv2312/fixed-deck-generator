from typing import Literal

from pydantic import BaseModel, field_validator

from decks import limits

type UploadMime = Literal["image/png", "image/jpeg"]


class UploadManifest(BaseModel):
    """One uploaded picture. It is the ``<id>.json`` file next to the picture.

    ``alt`` and ``name`` come from outside and go into a prompt, so each stays one short line.
    """

    id: str
    path: str
    alt: str
    name: str
    mime: UploadMime
    width: int
    height: int

    @field_validator("alt")
    @classmethod
    def _short_alt(cls, value: str) -> str:
        return cls._line(value, limits.ALT_CHARS.value)

    @field_validator("name")
    @classmethod
    def _short_name(cls, value: str) -> str:
        return cls._line(value, limits.NAME_CHARS.value)

    @staticmethod
    def _line(value: str, limit: int) -> str:
        return " ".join(value.replace('"', "'").split())[:limit]
