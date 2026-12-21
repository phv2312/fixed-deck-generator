import json

from agents import RunConfig
from agents.testing import ScriptedModel, assistant_message, function_call

from decks.agents.context import DeckRuns
from decks.jobs.repos import JobStores
from decks.repos import ProjectRepositories, Repos
from tests.agents.conftest import make_context, make_runner
from tests.jobs.conftest import briefs, fake_writer, finished, make_jobs, spawn

RULE = "At most 5 bullets on a slide."
FACT = "Revenue of 2025 was 12 million."


def replies(count: int) -> ScriptedModel:
    return ScriptedModel([[assistant_message(f"reply {i}")] for i in range(count)])


async def chat(model: ScriptedModel, repos: Repos, jobs: DeckRuns, query: str) -> None:
    runner = make_runner(RunConfig(model=model, tracing_disabled=True))
    async for _ in await runner.start(query, make_context(repos, jobs=jobs)):
        pass


def times(model: ScriptedModel, text: str) -> int:
    """How often the last model call got ``text``."""
    return str(model.calls[-1].input).count(text)


async def test_the_deck_agent_gets_a_directive_once_and_again_on_a_change(  # FR-26
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    await project.memory.set_directives([RULE])
    model = replies(4)
    jobs = make_jobs(stores, repositories, fake_writer())

    await chat(model, project, jobs, "one")
    assert times(model, RULE) == 1
    await chat(model, project, jobs, "two")  # unchanged: only the history holds it
    assert times(model, RULE) == 1

    await project.memory.set_directives([RULE, "Write in Vietnamese."])
    await chat(model, project, jobs, "three")
    assert times(model, RULE) == 2  # the old message and the changed one

    await project.chat.clear_session()
    await chat(model, project, jobs, "four")  # a new session
    assert times(model, RULE) == 1


async def test_an_unread_directive_reaches_the_next_turn(  # FR-26
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    await project.memory.set_directives([RULE])
    model = ScriptedModel([RuntimeError("down"), [assistant_message("ok")]])
    jobs = make_jobs(stores, repositories, fake_writer())

    await chat(model, project, jobs, "one")  # the model never answered
    await chat(model, project, jobs, "two")

    assert times(model, RULE) == 1


async def test_each_writer_gets_the_directives_and_no_knowledge(  # FR-26, FR-27
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    await project.memory.set_directives([RULE])
    await project.memory.add_knowledge(FACT, "Annual report")
    writer = fake_writer()
    jobs = make_jobs(stores, repositories, writer)

    await spawn(jobs)
    await finished(jobs)

    for slide_id in ("p1", "p2", "p3"):
        [brief] = briefs(writer, slide_id)
        assert brief.directives == [RULE]
        assert RULE in brief.review_text
        assert "12 million" not in brief.model_dump_json()


async def test_the_deck_agent_finds_knowledge_with_its_source(  # FR-27
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    await project.memory.add_knowledge(FACT, "Annual report")
    await project.memory.add_knowledge("The office is in Hanoi.", "Website")
    arguments = {"slide_id": None, "knowledge_query": "revenue 2025"}
    model = ScriptedModel(
        [[function_call("status", arguments, call_id="c1")], [assistant_message("done")]]
    )

    await chat(model, project, make_jobs(stores, repositories, fake_writer()), "one")

    assert "12 million" not in str(model.calls[0].input)
    output = next(
        i for i in await project.chat.get_items() if i.get("type") == "function_call_output"
    )
    found = json.loads(str(output.get("output")))
    assert [(e["text"], e["source"]) for e in found["entries"]] == [(FACT, "Annual report")]
    assert "no permission" in found["note"]
