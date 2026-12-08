from typing import Annotated

from pydantic import BeforeValidator

Text = Annotated[str, BeforeValidator(lambda v: str(v) if isinstance(v, (int, float)) else v)]

TextList = list[Text]
