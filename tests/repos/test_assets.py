from pathlib import Path

import pytest

from decks.models.upload import UploadManifest
from decks.repos.assets import AssetRepository
from decks.repos.exceptions import AssetMissingError, AssetPathError
from decks.storages.local import LocalStorage


@pytest.fixture
def assets(tmp_path: Path) -> AssetRepository:
    return AssetRepository(LocalStorage(tmp_path))


def _upload(assets: AssetRepository, upload_id: str, mime: str = "image/jpeg") -> UploadManifest:
    return UploadManifest(
        id=upload_id,
        path=assets.upload_path(upload_id, mime),
        alt="a",
        name="a.jpg",
        mime=mime,
        width=1,
        height=1,
    )


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("assets/u1.png", True),
        ("assets/u12.jpg", True),
        ("assets/v1.png", False),
        ("assets/u1.svg", False),
        ("assets/../u1.png", False),
        ("/tmp/assets/u1.png", False),
        ("https://x.test/assets/u1.png", False),
        ("u1.png", False),
    ],
)
def test_is_asset_path(path: str, expected: bool) -> None:
    assert AssetRepository.is_asset_path(path) is expected


async def test_next_upload_id_follows_highest(assets: AssetRepository) -> None:
    assert await assets.next_upload_id() == "u1"
    await assets.save_upload(_upload(assets, "u1"), b"jpg")
    await assets.save_upload(_upload(assets, "u4", "image/png"), b"png")
    assert await assets.next_upload_id() == "u5"


async def test_read_errors(assets: AssetRepository) -> None:
    with pytest.raises(AssetPathError):
        await assets.read("../x.png")
    with pytest.raises(AssetMissingError):
        await assets.read("assets/u1.png")


async def test_read_needs_manifest(assets: AssetRepository, tmp_path: Path) -> None:
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "u1.png").write_bytes(b"png")
    with pytest.raises(AssetMissingError):
        await assets.read("assets/u1.png")


async def test_an_upload_is_saved_and_listed(assets: AssetRepository) -> None:
    upload = _upload(assets, "u1")
    await assets.save_upload(upload, b"jpg")

    assert upload.path == "assets/u1.jpg"
    assert await assets.read(upload.path) == b"jpg"
    assert await assets.exists(upload.path)
    assert await assets.uploads() == [upload]
