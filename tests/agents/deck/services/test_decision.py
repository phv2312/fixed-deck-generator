import asyncio
from unittest.mock import AsyncMock

import pytest
from agents import Agent, Runner
from agents.testing import ScriptedModel, assistant_message

from decks.agents.deck.models import SlideBrief
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.decision import UNKNOWN, DecisionModel
from decks.agents.exceptions import SlideReportedError
from decks.agents.usage import UsageMeter
from tests.agents.deck.conftest import (
    SECTION,
    autospec_checker,
    make_writer,
    run_config,
)

REFUSAL = "I cannot make this slide without the figures."


def decisions(model: ScriptedModel, *, timeout: float = 5) -> DecisionModel:
    agent = Agent[None](name="decision", instructions="one word")
    return DecisionModel(agent, DeckPrompts(), run_config(model), timeout=timeout)


async def decide(model: ScriptedModel, *, timeout: float = 5) -> str:
    service = decisions(model, timeout=timeout)
    return await service.decide("Which?", ("yes", "no"), "text", meter=UsageMeter())


@pytest.mark.parametrize(
    ("reply", "answer"),
    [("yes", "yes"), (' "No." ', "no"), ("maybe", UNKNOWN), ("yes, because", UNKNOWN)],
)
async def test_a_reply_outside_the_set_is_unknown(reply: str, answer: str) -> None:  # FR-25
    assert await decide(ScriptedModel([[assistant_message(reply)]])) == answer


async def test_an_error_is_unknown() -> None:  # FR-25
    assert await decide(ScriptedModel([RuntimeError("down")])) == UNKNOWN


async def test_a_timeout_is_unknown(monkeypatch: pytest.MonkeyPatch) -> None:  # FR-25
    async def never(*_: object, **__: object) -> None:
        await asyncio.Event().wait()

    monkeypatch.setattr(Runner, "run", AsyncMock(side_effect=never))

    assert await decide(ScriptedModel(), timeout=0) == UNKNOWN


async def test_a_refusal_in_words_stops_the_tries(brief: SlideBrief) -> None:
    model = ScriptedModel([[assistant_message(REFUSAL)]])
    judge = ScriptedModel([[assistant_message("refusal")]])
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
    model = ScriptedModel([[assistant_message(REFUSAL)], [assistant_message(SECTION)]])
    judge = ScriptedModel([[assistant_message(verdict)]])
    checker = autospec_checker()
    checker.check.return_value = []
    writer = make_writer(model, checker, decisions=decisions(judge))

    written = await writer.write(brief, meter=UsageMeter())

    assert written.html.text == SECTION
