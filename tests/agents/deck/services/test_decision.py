import asyncio

import pytest

from decks.agents.deck.models import SlideBrief
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.decision import UNKNOWN, DecisionModel
from decks.agents.engine import AgentSpec, ModelAnswer
from decks.agents.exceptions import SlideReportedError
from decks.agents.usage import UsageMeter
from tests.agents.deck.conftest import (
    SECTION,
    autospec_checker,
    make_writer,
)
from tests.agents.scripted import ScriptedEngine

REFUSAL = "I cannot make this slide without the figures."


def decisions(model: ScriptedEngine, *, timeout: float = 5) -> DecisionModel:
    agent = AgentSpec[None](name="decision", instructions="one word")
    return DecisionModel(agent, DeckPrompts(), model, timeout=timeout)


async def decide(model: ScriptedEngine, *, timeout: float = 5) -> str:
    service = decisions(model, timeout=timeout)
    return await service.decide("Which?", ("yes", "no"), "text", meter=UsageMeter())


@pytest.mark.parametrize(
    ("reply", "answer"),
    [("yes", "yes"), (' "No." ', "no"), ("maybe", UNKNOWN), ("yes, because", UNKNOWN)],
)
async def test_a_reply_outside_the_set_is_unknown(reply: str, answer: str) -> None:  # FR-25
    assert await decide(ScriptedEngine([reply])) == answer


async def test_an_error_is_unknown() -> None:  # FR-25
    assert await decide(ScriptedEngine([RuntimeError("down")])) == UNKNOWN


async def test_a_timeout_is_unknown() -> None:  # FR-25
    class Silent(ScriptedEngine):
        async def ask(self, *_: object) -> ModelAnswer:
            await asyncio.Event().wait()
            raise AssertionError

    assert await decide(Silent(), timeout=0) == UNKNOWN


async def test_a_refusal_in_words_stops_the_tries(brief: SlideBrief) -> None:
    model = ScriptedEngine([REFUSAL])
    judge = ScriptedEngine(["refusal"])
    writer = make_writer(model, autospec_checker(), decisions=decisions(judge))

    with pytest.raises(SlideReportedError) as raised:
        await writer.write(brief, meter=UsageMeter())

    assert raised.value.status == "needs_orchestrator"
    assert REFUSAL in raised.value.reason
    assert REFUSAL in str(judge.calls[0].input)
    model.assert_complete()


@pytest.mark.parametrize("verdict", ["broken", "no idea"])
async def test_without_a_clear_refusal_the_writer_is_asked_again(
    brief: SlideBrief, verdict: str
) -> None:
    model = ScriptedEngine([REFUSAL, SECTION])
    judge = ScriptedEngine([verdict])
    checker = autospec_checker()
    checker.check.return_value = []
    writer = make_writer(model, checker, decisions=decisions(judge))

    written = await writer.write(brief, meter=UsageMeter())

    assert written.html.text == SECTION
