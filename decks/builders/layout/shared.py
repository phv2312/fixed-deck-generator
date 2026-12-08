from collections.abc import Iterable
from typing import Annotated, cast

from pydantic import BeforeValidator


def _lines(v: object) -> list[str] | None:
    if v is None:
        return v
    if isinstance(v, (str, int, float)):
        return [str(v)]
    return [str(x) for x in cast(Iterable[object], v)]


Lines = Annotated[list[str], BeforeValidator(_lines)]  # text, number or a list of them -> list[str]


Txt = Annotated[str, BeforeValidator(lambda v: str(v) if isinstance(v, (int, float)) else v)]
