from pathlib import Path
from typing import ClassVar

from decks.api.payloads import PageResponse
from decks.api.uploads.payloads import UploadResponse

EXAMPLES = Path(__file__).parent / "examples"


class UploadExamples:
    ONE: ClassVar[UploadResponse] = UploadResponse.model_validate_json(
        (EXAMPLES / "upload.json").read_text()
    )
    LIST: ClassVar[PageResponse[UploadResponse]] = PageResponse[UploadResponse](
        items=[ONE], total=1
    )
