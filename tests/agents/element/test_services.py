import pytest
from agents import Agent
from agents.testing import ScriptedModel, assistant_message

from decks.agents.element.services import ElementAiEditor
from decks.agents.exceptions import ElementEditFailedError
from decks.agents.usage import UsageMeter
from decks.slides.validator import SlideValidator
from tests.agents.deck.conftest import SECTION, run_config

OLD = '<div class="h">Old</div>'
NEW = '<div class="h">New</div>'


def make_editor(model: ScriptedModel) -> ElementAiEditor:
    agent = Agent[None](name="edit-element", instructions="edit")
    return ElementAiEditor(agent, run_config(model), SlideValidator())


async def test_the_new_fragment_replaces_the_element() -> None:
    model = ScriptedModel([[assistant_message(f"```html\n{NEW}\n```")]])
    meter = UsageMeter()

    html = await make_editor(model).edit(OLD, "say New", SECTION, meter=meter)

    assert html == NEW
    sent = str(model.calls[0].input)
    assert OLD in sent
    assert "say New" in sent
    assert SECTION in sent
    assert meter.total.requests == 1


async def test_a_table_row_is_a_valid_fragment() -> None:
    row = "<tr><td>a</td><td>b</td></tr>"
    model = ScriptedModel([[assistant_message(row)]])

    assert await make_editor(model).edit(row, "same", SECTION, meter=UsageMeter()) == row


async def test_a_broken_fragment_is_sent_back_once() -> None:
    bad = '<div style="color:#fff">x</div>'
    model = ScriptedModel([[assistant_message(bad)], [assistant_message(NEW)]])

    html = await make_editor(model).edit(OLD, "x", SECTION, meter=UsageMeter())

    assert html == NEW
    assert "color-literal" in str(model.calls[1].input[-1])


async def test_a_fragment_that_stays_broken_fails() -> None:
    bad = "<script>x</script>"
    model = ScriptedModel([[assistant_message(bad)], [assistant_message(bad)]])

    with pytest.raises(ElementEditFailedError) as info:
        await make_editor(model).edit(OLD, "x", SECTION, meter=UsageMeter())

    assert "script" in info.value.reason


async def test_a_whole_section_is_not_an_element() -> None:
    model = ScriptedModel([[assistant_message(SECTION)], [assistant_message(SECTION)]])

    with pytest.raises(ElementEditFailedError):
        await make_editor(model).edit(OLD, "x", SECTION, meter=UsageMeter())


async def test_the_whole_slide_can_be_the_element() -> None:
    model = ScriptedModel([[assistant_message(SECTION)]])

    html = await make_editor(model).edit(SECTION, "same", SECTION, meter=UsageMeter())

    assert html == SECTION
