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
    "diagram": (
        "Draw a diagram that has a place or a path: an architecture, a network, the route of one "
        "request, a split of traffic, a failure, the states of a thing, a layout with zones. "
        "Prefer it to a text slide whenever the idea has a shape. Do not use it for a plain "
        "sequence, a matrix, a funnel or a breakdown: those have slide kinds. Returns the image "
        "path."
    ),
    "mockup": "Draw a simplified screen mockup. Returns the image path.",
}


def build_visual_agent(kind: VisualKind, prompts: VisualPromptBuilder) -> Agent[ProjectContext]:
    return Agent[ProjectContext](
        name=f"visual-{kind}",
        instructions=prompts.system(kind),
        tools=[make_save_tool(kind)],
        tool_use_behavior=stop_when_saved,
    )


def visual_enabled(ctx: RunContextWrapper[ProjectContext], _: object) -> bool:
    return ctx.context.visuals.available


def visual_tool(
    kind: VisualKind,
    prompts: VisualPromptBuilder,
    *,
    max_turns: int = VISUAL_MAX_TURNS,
) -> FunctionTool:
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
    prompts = VisualPromptBuilder()
    return [visual_tool(kind, prompts) for kind in ("diagram", "mockup")]
