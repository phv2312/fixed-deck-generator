import pytest
from pydantic import ValidationError

from decks.builders.pictures.image import pic
from decks.models.analytics import ExhibitSlide
from decks.models.chart import ChartSpec
from decks.models.elements import Chart, Image, ImageSource

BOX = {"x": 0, "y": 0, "w": 10, "h": 10}


def test_a_chart_element_and_an_exhibit_slide_share_one_spec() -> None:
    """Test that the chart of a slide and the spec of an element are the same class."""
    spec = ChartSpec(type="line", categories=["a"], series=[1])

    assert Chart(spec=spec, **BOX).spec is spec
    assert ExhibitSlide(title="t", chart=spec).chart is spec


def test_a_saved_chart_with_kind_and_data_loads_with_the_default_spec() -> None:
    """Test that a chart of the older shape is kept as a box with a placeholder spec."""
    chart = Chart.model_validate({"type": "chart", "kind": "pie", "data": {"a": 1}, **BOX})

    assert chart.spec.type == "column"


def test_a_series_needs_one_value_for_each_category() -> None:
    """Test that the validator of the shared spec runs on an element too."""
    with pytest.raises(ValidationError, match="needs 2 values"):
        Chart(spec={"type": "bar", "categories": ["a", "b"], "series": [1]}, **BOX)  # ty: ignore[invalid-argument-type]


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/data/projects/p1/assets/v12.png", ImageSource(kind="visual", id="v12")),
        ("assets/v3.png", ImageSource(kind="visual", id="v3")),
        ("https://x/assets/v3.jpg", None),
        ("/photos/cat.png", None),
    ],
)
def test_only_the_png_of_a_project_asset_has_a_visual_source(
    path: str, expected: ImageSource | None
) -> None:
    """Test that the source is read from the asset path and from nothing else."""
    assert ImageSource.of_path(path) == expected


def test_a_builder_picture_keeps_its_source() -> None:
    """Test that the image that a slide builder places carries where it came from."""
    [image] = pic("https://x/assets/v3.png", 0, 0, 10, 10)

    assert isinstance(image, Image)
    assert image.source == ImageSource(kind="visual", id="v3")
