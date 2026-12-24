import re
from dataclasses import dataclass

from pydantic_ai import Agent, ModelRetry, RunContext
from pydantic_ai.capabilities import AbstractCapability
from pydantic_ai.models import Model, ModelRequestContext

from decks import limits
from decks.agents.capabilities import ANSWER_CAPABILITIES
from decks.agents.element.prompts import ElementPrompts
from decks.agents.usage import BudgetCheck
from decks.slides.models import Issue

_FENCE = re.compile(r"^```[a-zA-Z]*\s*|\s*```$")
_TAG = re.compile(r"^\s*<[a-zA-Z]")
SECTION_TAG = re.compile(r"^\s*<section\b", re.IGNORECASE)


@dataclass
class ElementEdit:
    """One edit of one element."""

    whole: bool  # the element is the slide
    budget_check: BudgetCheck | None = None
    problem: str = ""  # why the last reply was rejected


@dataclass
class BudgetGuard(AbstractCapability[ElementEdit]):
    """Stop before a model call when the token budget is used up."""

    async def before_model_request(
        self, ctx: RunContext[ElementEdit], request_context: ModelRequestContext
    ) -> ModelRequestContext:
        if ctx.deps.budget_check is not None:
            await ctx.deps.budget_check()
        return request_context


def build_element_agent(model: Model) -> Agent[ElementEdit, str]:
    """The agent that answers with the new HTML of one element.

    Its output is that HTML. A reply that is something else goes back to the model.
    """
    prompts = ElementPrompts()
    agent = Agent(
        model,
        name="edit-element",
        deps_type=ElementEdit,
        instructions=prompts.edit,
        retries={"output": limits.ELEMENT_ATTEMPTS.value - 1},
        capabilities=[*ANSWER_CAPABILITIES, BudgetGuard()],
    )

    @agent.output_validator
    def one_element(ctx: RunContext[ElementEdit], output: str) -> str:
        fragment = _FENCE.sub("", output.strip()).strip()
        if ctx.deps.whole:
            valid = SECTION_TAG.match(fragment) is not None
            problem = "return the whole <section> and nothing else"
        else:
            valid = _TAG.match(fragment) is not None and "<section" not in fragment.lower()
            problem = "return one HTML element and nothing else"
        if not valid:
            ctx.deps.problem = problem
            raise ModelRetry(prompts.retry([Issue(code="fragment", message=problem)]))
        return fragment

    return agent
