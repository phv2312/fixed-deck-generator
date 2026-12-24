from pydantic_ai import Agent, FunctionToolset, NativeOutput, RunContext, ToolOutput
from pydantic_ai.capabilities import RetryOnModelErrors
from pydantic_ai.models import Model
from pydantic_ai.usage import UsageLimits
from pydantic_ai_harness.detect_loops import DetectLoops
from pydantic_ai_harness.sub_agents import SubAgent, SubAgents, TaskControl

from decks import limits
from decks.agents.capabilities import ANSWER_CAPABILITIES, TURN_CAPABILITIES
from decks.agents.context import ProjectContext
from decks.agents.deck.capabilities import GeneratingPhase, ProjectBudget
from decks.agents.deck.models import Review
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.examples import FewShotLibrary
from decks.agents.deck.services.writing import SlideWriting
from decks.agents.deck.tools import DECK_TOOLS
from decks.agents.upload.prompts import UploadPrompts

WRITER_NAME = "slide-writer"
HOW_TO_ANSWER = (
    "Your task names one slide id. Call read_brief with it, then call save_slide with the HTML of "
    "that slide. Do not answer with the HTML as text."
)


def build_writer_agent(
    model: Model, writing: SlideWriting, *, attempts: int, concurrency: int
) -> Agent[ProjectContext, str]:
    """The agent that writes one slide. Its output is the act of saving it."""
    return Agent(
        model,
        name=WRITER_NAME,
        deps_type=ProjectContext,
        instructions=[DeckPrompts().writer(FewShotLibrary().load()), HOW_TO_ANSWER],
        tools=[writing.read_brief],
        output_type=ToolOutput(writing.save_slide, name="save_slide"),
        retries={"output": attempts - 1},
        # The other writers wait for their turn.
        max_concurrency=concurrency,
        capabilities=[
            *ANSWER_CAPABILITIES,
            GeneratingPhase(writing),
            ProjectBudget(),
            RetryOnModelErrors(max_attempts=limits.WRITER_MODEL_TRIES.value),
        ],
    )


def build_deck_agent(
    model: Model, writer: Agent[ProjectContext, str]
) -> Agent[ProjectContext, str]:
    """The agent that talks to the user. Harness gives it the tools that direct the writers."""
    prompts = DeckPrompts()

    async def instructions(ctx: RunContext[ProjectContext]) -> str:
        uploads = await ctx.deps.repos.assets.uploads()
        return prompts.deck(uploads=UploadPrompts().listing(uploads))

    writers = SubAgents(
        agents=[
            SubAgent(
                writer,
                name=WRITER_NAME,
                description="Writes or rewrites one slide of the plan and saves it.",
                usage_limits=UsageLimits(request_limit=limits.WRITER_TURNS.value),
                timeout=limits.WRITER_SECONDS.value,
            )
        ],
        # Each writer counts its own requests and stores its own tokens: see ProjectBudget.
        forward_usage=False,
        task_control=TaskControl(auto_background_after=limits.FOREGROUND_SECONDS.value),
    )
    agent = Agent(
        model,
        name="deck",
        deps_type=ProjectContext,
        instructions=instructions,
        # One at a time: two edits of the plan or the deck at once would lose one change.
        toolsets=[FunctionToolset(DECK_TOOLS, sequential=True, strict=True)],
        capabilities=[*TURN_CAPABILITIES, DetectLoops(), writers],
    )

    # The model gets it once, then only when it changed. It holds titles that the user wrote.
    @agent.state(authority="user")
    async def deck_state(ctx: RunContext[ProjectContext]) -> dict[str, str]:
        repos = ctx.deps.repos
        plan = await repos.plan.get()
        deck = await repos.deck.find()
        return {
            s.id: f"{s.title} ({'written' if deck and deck.slide(s.id) else 'not written'})"
            for s in plan.slides
        }

    return agent


def build_slide_reviewer_agent(model: Model) -> Agent[object, Review]:
    """The agent that looks at a slide and answers with a ``Review``. It has no tools."""
    return Agent(
        model,
        name="slide-reviewer",
        instructions=DeckPrompts().reviewer,
        output_type=NativeOutput(Review),
        capabilities=ANSWER_CAPABILITIES,
    )
