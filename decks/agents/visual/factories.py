from agents import Agent, FunctionTool, RunContextWrapper, Tool
from agents.agent_tool_input import StructuredToolInputBuilderOptions

from decks.agents.context import ProjectContext
from decks.agents.visual.tools import make_save_tool, stop_when_saved
from decks.visuals.models import VisualKind, VisualRequest
from decks.visuals.prompts import VisualPromptBuilder

VISUAL_MAX_TURNS = 5  # model calls one visual agent may use

FAILED = (
    "The visual could not be made. Do not set content.image. Choose a text-only slide kind "
    "for this slide and tell the user that the picture failed."
)

DESCRIPTIONS = {
    "diagram": "Draw a flow, structure or relation diagram. Returns the image path.",
    "mockup": "Draw a simplified screen mockup. Returns the image path.",
}


def build_visual_agent(kind: VisualKind, prompts: VisualPromptBuilder) -> Agent[ProjectContext]:
    """Create the visual agent of ``kind``. It ends when its picture is saved."""
    return Agent[ProjectContext](
        name=f"visual-{kind}",
        instructions=prompts.system(kind),
        tools=[make_save_tool(kind)],
        tool_use_behavior=stop_when_saved,
    )


def visual_enabled(ctx: RunContextWrapper[ProjectContext], _: object) -> bool:
    """The visual tools exist only when Chrome is installed."""
    return ctx.context.visuals.available


def visual_tool(
    kind: VisualKind,
    prompts: VisualPromptBuilder,
    *,
    max_turns: int = VISUAL_MAX_TURNS,
) -> FunctionTool:
    """Wrap the visual agent of ``kind`` as a tool: ``create_<kind>``."""
    agent = build_visual_agent(kind, prompts)

    def build_input(options: StructuredToolInputBuilderOptions) -> str:
        params = options["params"]
        request = (
            params if isinstance(params, VisualRequest) else VisualRequest.model_validate(params)
        )
        return prompts.request(request)

    return agent.as_tool(
        tool_name=f"create_{kind}",
        tool_description=DESCRIPTIONS[kind],
        parameters=VisualRequest,
        input_builder=build_input,
        is_enabled=visual_enabled,
        failure_error_function=lambda _ctx, _error: FAILED,
        max_turns=max_turns,
    )


def visual_tools() -> list[Tool]:
    """Return the two visual tools: diagram and mockup. A chart is a slide kind, not a picture."""
    prompts = VisualPromptBuilder()
    return [visual_tool(kind, prompts) for kind in ("diagram", "mockup")]
