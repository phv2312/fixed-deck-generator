from dataclasses import dataclass
from typing import Any

from pydantic_ai import RunContext
from pydantic_ai.capabilities import AbstractCapability, WrapRunHandler
from pydantic_ai.messages import ModelResponse
from pydantic_ai.models import ModelRequestContext
from pydantic_ai.run import AgentRunResult

from decks.agents.context import ProjectContext
from decks.agents.deck.services.writing import SlideWriting
from decks.agents.usage import RunTokens


@dataclass
class ProjectBudget(AbstractCapability[ProjectContext]):
    """Stop before a model call when the project has no tokens left, and store what it used."""

    async def before_model_request(
        self, ctx: RunContext[ProjectContext], request_context: ModelRequestContext
    ) -> ModelRequestContext:
        await ctx.deps.repos.usage.ensure_available()
        return request_context

    async def after_model_request(
        self,
        ctx: RunContext[ProjectContext],
        *,
        request_context: ModelRequestContext,
        response: ModelResponse,
    ) -> ModelResponse:
        usage = response.usage
        await ctx.deps.repos.usage.record(
            RunTokens.of_request(usage.input_tokens, usage.cache_read_tokens, usage.output_tokens)
        )
        return response


@dataclass
class GeneratingPhase(AbstractCapability[ProjectContext]):
    """Keep the project in the phase ``generating`` while writers add its slides."""

    writing: SlideWriting

    async def wrap_run(
        self, ctx: RunContext[ProjectContext], *, handler: WrapRunHandler
    ) -> AgentRunResult[Any]:
        await self.writing.started(ctx.deps.repos)
        try:
            return await handler()
        finally:
            await self.writing.stopped(ctx.deps.repos)
