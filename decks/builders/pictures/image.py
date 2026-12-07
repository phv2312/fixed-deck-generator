"""Image placement with a placeholder for missing files."""

import os
from typing import Literal

from decks.builders.common import mid_text
from decks.design import RADIUS, RULE, TYPE
from decks.models.elements import Element, Image, ImageSource, Line, Shape


def can_show(src: str) -> bool:
    """Return ``True`` for a URL, a project asset path, or a file that exists.

    The caller checks that an asset is stored. Only the storage of the project knows that.
    """
    if src.startswith(("http://", "https://", "data:")):
        return True
    asset = src.startswith("assets/") and ImageSource.of_path(src) is not None
    return asset or os.path.isfile(src)


def pic(
    src: str, x: float, y: float, w: float, h: float, fit: Literal["cover", "contain"] = "cover"
) -> list[Element]:
    """Return the picture, or a labelled placeholder when the file does not exist."""
    if can_show(src):
        return [Image(src=src, x=x, y=y, w=w, h=h, fit=fit, source=ImageSource.of_path(src))]
    return [
        Shape(x=x, y=y, w=w, h=h, fill="grid", opacity=0.45),
        Line(x1=x, y1=y, x2=x + w, y2=y + h, color="muted", width=RULE["hair"]),
        Line(x1=x + w, y1=y, x2=x, y2=y + h, color="muted", width=RULE["hair"]),
        Shape(x=x + w / 2 - 150, y=y + h / 2 - 20, w=300, h=40, fill="bg", radius=RADIUS["pill"]),
        mid_text(
            x=x + w / 2 - 150,
            y=y + h / 2 - 20,
            w=300,
            h=40,
            text=f"image: {os.path.basename(src)}",
            font_size=TYPE["small"],
            color="muted",
            align="center",
        ),
    ]
