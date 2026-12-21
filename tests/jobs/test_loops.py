from uuid import uuid4

import pytest
from agents import RunConfig
from agents.testing import ScriptedModel, assistant_message, function_call

from decks import limits
from decks.jobs.models import ORCHESTRATOR
from decks.jobs.repos import JobStores
from decks.repos import ProjectRepositories, Repos
from tests.agents.conftest import make_context, make_runner
from tests.jobs.conftest import fake_writer, make_jobs

FAILS = ("close", {"slide_ids": ["p9"]})  # there is no run, and no slide p9
WORKS = ("status", {"slide_id": None, "knowledge_query": "x"})


def looping(name: str, arguments: dict[str, object], times: int) -> ScriptedModel:
    calls = [[function_call(name, arguments, call_id=uuid4().hex)] for _ in range(times)]
    return ScriptedModel([*calls, [assistant_message("done")]])


@pytest.mark.parametrize(
    ("call", "times", "reports"),
    [
        (WORKS, limits.DONE_SAME_CALLS.value - 1, 0),
        (WORKS, limits.DONE_SAME_CALLS.value + 4, 1),
        (("ask_user", {"question": "", "options": None, "slide_id": None}), 2, 0),
        (("ask_user", {"question": "", "options": None, "slide_id": None}), 7, 1),
    ],
)
async def test_a_looping_agent_makes_exactly_one_report(  # FR-28
    stores: JobStores,
    repositories: ProjectRepositories,
    project: Repos,
    call: tuple[str, dict[str, object]],
    times: int,
    reports: int,
) -> None:
    woken: list[str] = []
    jobs = make_jobs(stores, repositories, fake_writer(), wake=woken.append)
    model = looping(*call, times)
    runner = make_runner(RunConfig(model=model, tracing_disabled=True))
    context = make_context(project, jobs=jobs)

    async for _ in await runner.start("go", context):
        pass

    pending = await stores.inbox.pending("demo", ORCHESTRATOR)
    assert [call[0] in m.body for m in pending] == [True] * reports
    assert len(woken) == reports


async def test_a_message_of_the_user_starts_the_count_again(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    jobs = make_jobs(stores, repositories, fake_writer())
    for _ in range(2):
        for _ in range(limits.FAILED_SAME_CALLS.value - 1):
            await jobs.tool_called("demo", FAILS[0], '{"slide_ids": ["p9"]}', failed=True)
        await jobs.user_spoke("demo")

    assert await stores.inbox.pending("demo", ORCHESTRATOR) == []
