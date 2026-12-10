from agents import Agent

from decks.agents.upload.prompts import UploadPrompts


def build_describe_agent() -> Agent[None]:
    return Agent[None](name="describe-picture", instructions=UploadPrompts().describe)
