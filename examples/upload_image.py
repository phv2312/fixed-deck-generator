"""Upload a picture to a project, and show it on a slide. The model describes the picture.

    uv run python -m examples.upload_image path/to/picture.png

The picture is normalised (size, format), described by a vision model, and saved as
``assets/u1.*``. The description becomes its alt text. Needs the AZURE_OPENAI_* variables.
"""

import asyncio
import sys
from pathlib import Path

from decks.api.uploads.models import UploadLimits
from decks.api.uploads.services import UploadService
from decks.container import Container
from examples._common import export_html, fresh_project, make_settings, seed_picture_deck


async def main(picture: Path) -> None:
    settings = make_settings(needs_model=True)
    async with Container(settings) as container:
        repos = await fresh_project(container)
        service = UploadService(
            container.repositories,
            container.image_describer,
            UploadLimits(settings.upload_max_bytes, settings.upload_max_count),
        )
        manifest = await service.add(repos.project_id, picture.name, picture.read_bytes())
        print(f"uploaded {manifest.id}: {manifest.path} {manifest.width}x{manifest.height}")
        print("alt text:", manifest.alt)

        await seed_picture_deck(repos, manifest.path, manifest.alt[:80])
        print("html:", await export_html(repos, "upload_image"))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m examples.upload_image <path to a picture>")
    asyncio.run(main(Path(sys.argv[1])))
