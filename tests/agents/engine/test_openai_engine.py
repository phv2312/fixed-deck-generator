from agents import Agent, RunConfig
from agents.testing import ScriptedModel, assistant_message
from agents.usage import Usage

from decks.agents.engine.openai_engine import OpenAIEngine


async def test_an_answer_has_the_text_the_usage_and_the_history() -> None:
    usage = Usage(requests=1, input_tokens=100, output_tokens=5)
    usage.input_tokens_details.cached_tokens = 60
    model = ScriptedModel([[assistant_message("pong")]], default_usage=usage)
    engine = OpenAIEngine(RunConfig(model=model, tracing_disabled=True))

    answer = await engine.ask(Agent[None](name="echo"), "ping")

    assert answer.output == "pong"
    assert (answer.usage.input, answer.usage.cached_input, answer.usage.output) == (100, 60, 5)
    assert [item.get("role") for item in answer.history] == ["user", "assistant"]
