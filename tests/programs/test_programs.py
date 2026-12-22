import asyncio
from pathlib import Path

import pytest
from agents.testing import ScriptedModel, assistant_message, function_call
from agents.usage import Usage

from decks.agents.research.factories import build_researcher_agent
from decks.jobs.repos import JobStores, ProgramRepository
from decks.programs.exceptions import ProgramRunningError, ProgramsUnavailableError
from decks.programs.models import CallResult, Program
from decks.programs.services import GO_ON, STOP
from decks.repos import ProjectRepositories, Repos
from tests.jobs.conftest import make_jobs
from tests.programs.conftest import make_programs, model_of, reached

THREE = "result = [ask(f'q{i}') for i in range(3)]"


def asked(model: ScriptedModel) -> int:
    return len(model.calls)


class HangingModel(ScriptedModel):
    """A model that does not answer any more after its replies."""

    async def get_response(self, *args: object, **kwargs: object) -> object:
        if not self.remaining_steps:
            await asyncio.Event().wait()
        return await super().get_response(*args, **kwargs)


async def test_a_program_runs_its_script_and_counts_its_tokens(
    stores: JobStores, repositories: ProjectRepositories, project: Repos, tmp_path: Path
) -> None:
    model = model_of("```python\nresult = ask('how many?')\n```", "seven")
    programs = make_programs(stores, repositories, model, tmp_path)

    await programs.start("demo", "count")
    program = await reached(programs, "done", "failed")

    assert (program.status, program.result) == ("done", "seven")
    assert program.args["goal"] == "count"
    assert (await project.usage.get()).used.requests == 2


async def test_a_restart_does_not_make_a_finished_call_again(  # FR-32
    stores: JobStores, repositories: ProjectRepositories, project: Repos, tmp_path: Path
) -> None:
    script = "first = [ask('a'), ask('a')]\nresult = first + [ask('b')]"
    stuck = HangingModel([[assistant_message(r)] for r in (script, "one", "two")])
    programs = make_programs(stores, repositories, stuck, tmp_path)
    await programs.start("demo", "goal")
    store = ProgramRepository(tmp_path / "runs.db")
    async with asyncio.timeout(10):
        while (found := await store.latest("demo")) is None or len(found.journal) < 2:
            await asyncio.sleep(0.01)
    await programs.shutdown()  # the process stops during the third call

    again = model_of("three")
    programs = make_programs(stores, repositories, again, tmp_path)
    await programs.resume()
    program = await reached(programs, "done", "failed")

    # The same question asked twice has two entries, and neither is asked again.
    assert program.result == ["one", "two", "three"]
    assert asked(again) == 1


async def test_a_program_that_passes_its_bound_asks_the_user(  # FR-32
    stores: JobStores, repositories: ProjectRepositories, project: Repos, tmp_path: Path
) -> None:
    replies = [str(i) for i in range(22)]
    model = model_of("result = [ask(f'q{i}') for i in range(22)]", *replies)
    programs = make_programs(stores, repositories, model, tmp_path)

    await programs.start("demo", "goal")
    program = await reached(programs, "waiting", "failed", "done")

    assert program.status == "waiting"
    assert (len(program.journal), asked(model)) == (20, 21)
    [question] = await stores.questions.open("demo")
    assert question.program_id == program.id and question.options == [GO_ON, STOP]

    # A cancel of the writers leaves the question of the program.
    jobs = make_jobs(stores, repositories, writer=None)  # ty: ignore[invalid-argument-type]
    await jobs.cancel("demo")
    await jobs.answer("demo", question.id, GO_ON)
    await programs.answered("demo")
    program = await reached(programs, "done", "failed")

    assert program.result == replies
    assert asked(model) == 23  # the script once, and each of the 22 calls once
    assert await stores.inbox.pending("demo", "orchestrator") == []


async def test_bound_counts_task_and_ask_and_stop_ends_the_program(  # FR-32
    stores: JobStores, repositories: ProjectRepositories, project: Repos, tmp_path: Path
) -> None:
    script = "a = [task(f't{i}') for i in range(12)]\nresult = [ask(f'q{i}') for i in range(12)]"
    model = model_of(script, *["x"] * 24)
    programs = make_programs(stores, repositories, model, tmp_path)

    await programs.start("demo", "goal")
    await reached(programs, "waiting")
    [question] = await stores.questions.open("demo")
    jobs = make_jobs(stores, repositories, writer=None)  # ty: ignore[invalid-argument-type]
    await jobs.answer("demo", question.id, STOP)
    await programs.answered("demo")
    program = await reached(programs, "cancelled")

    assert (len(program.journal), asked(model)) == (20, 21)


async def test_a_program_that_uses_up_its_tokens_asks_the_user(
    stores: JobStores, repositories: ProjectRepositories, project: Repos, tmp_path: Path
) -> None:
    model = model_of(THREE, "a", "b", "c")
    programs = make_programs(stores, repositories, model, tmp_path)
    model.set_default_usage(Usage(requests=1, input_tokens=9, output_tokens=1, total_tokens=10))
    await project.usage.set_budget(5)

    await programs.start("demo", "goal")
    program = await reached(programs, "waiting", "failed", "done")

    assert program.status == "waiting"
    assert asked(model) == 1  # the script was written; no call was made after the budget
    assert (await programs.cancel("demo")) is not None
    assert await stores.questions.open("demo") == []


async def test_a_task_that_uses_up_its_tokens_gives_no_answer(
    stores: JobStores, repositories: ProjectRepositories, project: Repos, tmp_path: Path
) -> None:
    script = """
try:
    result = task("read a lot").result()
except CallFailed as error:
    result = str(error)
"""
    model = ScriptedModel(
        [
            [assistant_message(script)],
            [function_call("fetch", {"url": "file:///x"}, call_id="c")],
        ]
    )
    model.set_default_usage(Usage(requests=1, input_tokens=90, output_tokens=10, total_tokens=100))
    programs = make_programs(stores, repositories, model, tmp_path, task_tokens=50)

    await programs.start("demo", "goal")
    program = await reached(programs, "done", "failed", "waiting")

    assert "used up its tokens" in str(program.result)
    assert asked(model) == 2  # no model request after the cap


async def test_a_program_that_passes_its_token_bound_asks_the_user(
    stores: JobStores, repositories: ProjectRepositories, project: Repos, tmp_path: Path
) -> None:
    model = model_of(THREE, "a", "b", "c")
    model.set_default_usage(Usage(requests=1, input_tokens=9, output_tokens=1, total_tokens=10))
    programs = make_programs(stores, repositories, model, tmp_path, token_bound=15)

    await programs.start("demo", "goal")
    program = await reached(programs, "waiting", "failed", "done")

    assert (program.status, program.tokens, asked(model)) == ("waiting", 20, 2)


async def test_no_program_starts_inside_a_program(  # FR-32
    stores: JobStores, repositories: ProjectRepositories, project: Repos, tmp_path: Path
) -> None:
    model = model_of("result = ask('wait')", "never")
    programs = make_programs(stores, repositories, model, tmp_path)
    await programs.start("demo", "goal")

    with pytest.raises(ProgramRunningError):
        await programs.start("demo", "another")

    await programs.cancel("demo")
    # A task has one tool, and it starts nothing.
    assert [t.name for t in build_researcher_agent().tools] == ["fetch"]


async def test_a_task_that_asks_for_a_program_gets_none(  # FR-32
    stores: JobStores, repositories: ProjectRepositories, project: Repos, tmp_path: Path
) -> None:
    model = ScriptedModel(
        [
            [assistant_message("result = task('nest').result()")],
            [function_call("start_program", {"goal": "nested"}, call_id="c")],
        ]
    )
    programs = make_programs(stores, repositories, model, tmp_path)

    await programs.start("demo", "goal")
    program = await reached(programs, "failed", "done")

    assert program.status == "failed" and "ModelBehaviorError" in program.error
    assert asked(model) == 2


async def test_a_reply_must_fit_the_schema(
    stores: JobStores, repositories: ProjectRepositories, project: Repos, tmp_path: Path
) -> None:
    schema = {"type": "object", "properties": {"n": {"type": "integer"}}, "required": ["n"]}
    script = f"""
result = [ask("a", {schema})]
try:
    ask("b", {schema})
except CallFailed as error:
    result.append("failed")
"""
    model = model_of(script, '{"n": "one"}', '```json\n{"n": 1}\n```', "no", '{"m": 1}')
    programs = make_programs(stores, repositories, model, tmp_path)

    await programs.start("demo", "goal")
    program = await reached(programs, "done", "failed")

    assert program.result == [{"n": 1}, "failed"]
    assert "refused" in str(model.calls[2].input)


async def test_a_task_gets_the_results_of_the_tasks_before_it(
    stores: JobStores, repositories: ProjectRepositories, project: Repos, tmp_path: Path
) -> None:
    script = "a = task('first')\nresult = task('second', after=[a]).result()"
    model = model_of(script, "ALPHA", "BETA")
    programs = make_programs(stores, repositories, model, tmp_path)

    await programs.start("demo", "goal")
    program = await reached(programs, "done", "failed")

    assert program.result == "BETA"
    assert "ALPHA" in str(model.calls[2].input)


async def test_a_server_without_a_sandbox_runs_no_program(  # FR-31
    stores: JobStores, repositories: ProjectRepositories, project: Repos, tmp_path: Path
) -> None:
    model = model_of("result = 1")
    programs = make_programs(stores, repositories, model, tmp_path, runner=None)

    with pytest.raises(ProgramsUnavailableError):
        await programs.start("demo", "goal")
    await ProgramRepository(tmp_path / "runs.db").save(
        Program(
            id="p",
            project_id="demo",
            goal="g",
            status="running",
            script="result = 1",
            journal={"k": CallResult(value=1)},
            token_bound=1,
        )
    )
    await programs.resume()

    program = await reached(programs, "failed", "done")
    assert program.status == "failed" and asked(model) == 0
