import asyncio
from pathlib import Path
from typing import Literal

from agents import function_tool
from agents.tool_context import ToolContext

from decks.agents.research.fetch import Fetcher
from decks.agents.tool_errors import tool_error

SKILLS = Path(__file__).parent / "skills"

type SkillName = Literal["workflow", "loop", "audit", "deep_research", "migrate", "gather"]


@function_tool(failure_error_function=tool_error)
async def fetch(ctx: ToolContext[Fetcher], url: str) -> str:
    """Read one public web page as text. There is no search: you need the URL."""
    return await asyncio.to_thread(ctx.context.fetch, url)


@function_tool(failure_error_function=tool_error)
async def read_skill(name: SkillName) -> str:
    """Read one pattern for a program, with an example script."""
    return (SKILLS / f"{name}.md").read_text(encoding="utf-8")
