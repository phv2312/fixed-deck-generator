from pathlib import Path

import pytest

from decks.prompting.exceptions import PromptTemplateNotFoundError, PromptVariableMissingError
from decks.prompting.services import PromptTemplates


@pytest.fixture
def templates(tmp_path: Path) -> PromptTemplates:
    (tmp_path / "greet.j2").write_text("Hello {{ name }}.\n")
    return PromptTemplates(tmp_path)


def test_render_substitutes_variables_and_drops_the_last_newline(
    templates: PromptTemplates,
) -> None:
    assert templates.render("greet.j2", name="Ada") == "Hello Ada."


@pytest.mark.parametrize(
    "value",
    [
        "{}",
        '{"a": 1}',
        "<b>&amp;</b>",
        "{{ not_a_variable }}",
    ],
)
def test_render_keeps_braces_and_markup_of_a_value(templates: PromptTemplates, value: str) -> None:
    assert templates.render("greet.j2", name=value) == f"Hello {value}."


def test_render_raises_when_a_variable_is_missing(templates: PromptTemplates) -> None:
    with pytest.raises(PromptVariableMissingError, match=r"greet\.j2"):
        templates.render("greet.j2")


def test_render_raises_when_the_template_does_not_exist(templates: PromptTemplates) -> None:
    with pytest.raises(PromptTemplateNotFoundError, match=r"nope\.j2"):
        templates.render("nope.j2")
