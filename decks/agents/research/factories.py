from agents import Agent

from decks.agents.research.fetch import Fetcher
from decks.agents.research.prompts import ResearchPrompts
from decks.agents.research.tools import fetch, read_skill


def build_program_author_agent() -> Agent[None]:
    """The agent that writes the script of a program. It can only read the skills."""
    return Agent[None](
        name="program-author", instructions=ResearchPrompts().author, tools=[read_skill]
    )


def build_researcher_agent() -> Agent[Fetcher]:
    """The agent of a ``task`` call. It can fetch pages; it cannot start a program."""
    return Agent[Fetcher](
        name="researcher", instructions=ResearchPrompts().researcher, tools=[fetch]
    )


def build_asker_agent() -> Agent[Fetcher]:
    """The agent of an ``ask`` call. It has no tools."""
    return Agent[Fetcher](name="asker", instructions=ResearchPrompts().asker)
