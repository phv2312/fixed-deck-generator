import asyncio
import re
import sys
from pathlib import Path

import pytest
from agents import RunConfig
from agents.testing import ScriptedModel, assistant_message

from decks.agents.research.factories import (
    build_asker_agent,
    build_program_author_agent,
    build_researcher_agent,
)
from decks.agents.research.fetch import Fetcher
from decks.agents.research.services import ResearchService
from decks.agents.research.tools import SKILLS
from decks.jobs.repos import JobStores, ProgramRepository
from decks.programs.models import Program
from decks.programs.runner import ProcessRunner, ProgramRunner
from decks.programs.services import Programs
from decks.repos import ProjectRepositories, Repos
from tests.conftest import make_repositories


class TrustedRunner(ProcessRunner):
    """No sandbox: only for the scripts of these tests, on every platform."""

    def command(self, source: str) -> list[str]:
        return [sys.executable, "-I", "-B", "-c", source]


TRUSTED = TrustedRunner()


def skill_script(name: str) -> str:
    found = re.search(r"```python\n(.*?)```", (SKILLS / f"{name}.md").read_text(), re.DOTALL)
    assert found
    return found[1]


def model_of(*replies: str) -> ScriptedModel:
    return ScriptedModel([[assistant_message(r)] for r in replies])


def make_programs(
    stores: JobStores,
    repositories: ProjectRepositories,
    model: ScriptedModel,
    tmp_path: Path,
    *,
    runner: ProgramRunner | None = TRUSTED,
    token_bound: int = 10**9,
    task_tokens: int = 10**9,
) -> Programs:
    research = ResearchService(
        build_program_author_agent(),
        build_researcher_agent(),
        build_asker_agent(),
        fetcher=Fetcher(),
        run_config=RunConfig(model=model, tracing_disabled=True),
    )
    return Programs(
        ProgramRepository(tmp_path / "runs.db"),
        repositories,
        stores.questions,
        research,
        runner=runner,
        token_bound=token_bound,
        task_tokens=task_tokens,
    )


async def reached(programs: Programs, *statuses: str) -> Program:
    async with asyncio.timeout(10):
        while True:
            program = await programs.latest("demo")
            assert program is not None
            if program.status in statuses:
                return program
            await asyncio.sleep(0.01)


@pytest.fixture
def repositories(tmp_path: Path) -> ProjectRepositories:
    return make_repositories(tmp_path)


@pytest.fixture
async def project(repositories: ProjectRepositories) -> Repos:
    return await repositories.create("demo", "Demo")


@pytest.fixture
def stores(tmp_path: Path) -> JobStores:
    return JobStores.at(tmp_path / "runs.db")
