import json
from pathlib import Path
from typing import get_args

import pytest
from agents.testing import ScriptedModel, assistant_message, function_call

from decks.agents.research.tools import SKILLS, SkillName
from decks.jobs.repos import JobStores
from decks.models.plan import ContentBlock, Plan, PlannedSlide
from decks.repos import ProjectRepositories, Repos
from tests.programs.conftest import make_programs, reached, skill_script

# One reply that fits each schema of the six scripts: a model that always answers the same.
REPLY = json.dumps(
    {
        "good": True,
        "problem": "",
        "problems": ["stale figure"],
        "real": True,
        "questions": ["q1", "q2"],
        "fact": "f",
        "source": "https://example.com",
    }
)
NAMES = get_args(SkillName.__value__)


@pytest.fixture
async def planned(project: Repos) -> None:
    slides = [
        PlannedSlide(id=f"p{i}", purpose="explain", title=f"Slide {i}", content=ContentBlock())
        for i in (1, 2)
    ]
    await project.plan.save(Plan(slides=slides))


def test_each_of_the_six_patterns_is_a_skill() -> None:  # FR-33
    assert sorted(p.stem for p in SKILLS.glob("*.md")) == sorted(NAMES)
    assert len(NAMES) == 6


@pytest.mark.parametrize("name", NAMES)
async def test_the_script_of_a_skill_runs_with_a_fake_model(  # FR-33
    name: str,
    stores: JobStores,
    repositories: ProjectRepositories,
    planned: None,
    tmp_path: Path,
) -> None:
    author = [
        [function_call("read_skill", {"name": name}, call_id="c")],
        [assistant_message(f"```python\n{skill_script(name)}```")],
    ]
    model = ScriptedModel(author + [[assistant_message(REPLY)] for _ in range(20)])
    programs = make_programs(stores, repositories, model, tmp_path)

    await programs.start("demo", "goal")
    program = await reached(programs, "done", "failed", "waiting")

    assert (program.status, program.error) == ("done", "")
    assert program.result
    assert "```python" in str(model.calls[1].input)  # the author read the skill
