from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import ClassVar

import structlog
from agents import Agent, RunConfig, Runner

from decks.agents.element.context import ElementContext
from decks.agents.element.prompts import ElementPrompts
from decks.agents.element.tools import CHART_TOOLS, IMAGE_TOOLS, TABLE_TOOLS, stop_when_saved
from decks.agents.exceptions import (
    ElementEditFailedError,
    ElementNotEditableError,
)
from decks.agents.services.deck_editor import DeckEditor
from decks.agents.usage import UsageMeter
from decks.models.elements import Element, Image
from decks.models.theme import ThemeName
from decks.repos import AssetRepository, DeckRepository, PlanRepository
from decks.visuals.models import PICTURE_SIZE
from decks.visuals.prompts import VisualPromptBuilder
from decks.visuals.service import VisualService

logger = structlog.get_logger()
MAX_TURNS = 8  # model calls of one run
MAX_FIX_ROUNDS = 2  # extra runs that fix layout errors of the element


class ElementHandler(ABC):
    KEY: ClassVar[str]

    def __init__(self, prompts: ElementPrompts) -> None:
        self._prompts = prompts

    @abstractmethod
    def agent(self) -> Agent[ElementContext]: ...

    async def check(self, element: Element, context: ElementContext) -> None:
        return None

    async def request(self, element: Element, instruction: str, context: ElementContext) -> str:
        return f"Instruction: {instruction}"


class TableHandler(ElementHandler):
    KEY = "table"

    def agent(self) -> Agent[ElementContext]:
        return Agent[ElementContext](
            name="edit-table",
            instructions=self._prompts.element("table"),
            tools=list(TABLE_TOOLS),
        )


class ChartHandler(ElementHandler):
    KEY = "chart"

    def agent(self) -> Agent[ElementContext]:
        return Agent[ElementContext](
            name="edit-chart",
            instructions=self._prompts.element("chart"),
            tools=list(CHART_TOOLS),
            tool_use_behavior=stop_when_saved,
        )


class VisualImageHandler(ElementHandler):
    KEY = "image.visual"

    def __init__(
        self,
        prompts: ElementPrompts,
        *,
        visual_prompts: VisualPromptBuilder | None = None,
    ) -> None:
        super().__init__(prompts)
        self._visual_prompts = visual_prompts or VisualPromptBuilder()

    def agent(self) -> Agent[ElementContext]:
        return Agent[ElementContext](
            name="edit-image",
            instructions=self._prompts.element(
                "image", visual=self._visual_prompts.system("diagram")
            ),
            tools=list(IMAGE_TOOLS),
            tool_use_behavior=stop_when_saved,
        )

    async def check(self, element: Element, context: ElementContext) -> None:
        if not context.visuals.available:
            raise ElementNotEditableError(element.id, element.type, "Chrome is not installed")
        if context.parent_visual is None or await context.assets.svg(context.parent_visual) is None:
            raise ElementNotEditableError(
                element.id, element.type, "the SVG of the picture is missing"
            )

    async def request(self, element: Element, instruction: str, context: ElementContext) -> str:
        width, height = PICTURE_SIZE
        svg = await context.assets.svg(context.parent_visual or "")
        return (
            f'use viewBox="0 0 {width} {height}"\ninstruction: {instruction}\ncurrent SVG:\n{svg}'
        )


class ElementAiEditor:
    def __init__(
        self,
        run_config: RunConfig | None = None,
        *,
        visuals: Callable[[AssetRepository], VisualService] = VisualService,
        prompts: ElementPrompts | None = None,
    ) -> None:
        prompts = prompts or ElementPrompts()
        self._run_config = run_config or RunConfig()
        self._visuals = visuals
        handlers = (
            TableHandler(prompts),
            ChartHandler(prompts),
            VisualImageHandler(prompts),
        )
        self._handlers = {h.KEY: h for h in handlers}

    async def edit(
        self,
        plan: PlanRepository,
        deck: DeckRepository,
        assets: AssetRepository,
        slide_id: str,
        element_id: str,
        instruction: str,
        meter: UsageMeter,
    ) -> str:
        editor = DeckEditor(plan, deck)
        element = await editor.element(slide_id, element_id)
        handler = self._handler(element)
        theme = (await plan.get()).effective_theme
        context = self._context(assets, editor, slide_id, element, theme)
        await handler.check(element, context)
        agent = handler.agent()
        message = await handler.request(element, instruction, context)
        reply = ""
        # Only the errors that the edit brings are the agent's to fix.
        known = {i.code for i in await editor.element_issues(slide_id, element_id)}
        for _ in range(1 + MAX_FIX_ROUNDS):
            reply = await self._run(agent, message, context, element_id, meter)
            issues = await editor.element_issues(slide_id, element_id)
            errors = [i for i in issues if i.severity == "error" and i.code not in known]
            if not errors:
                break
            problems = "; ".join(f"{i.code}: {i.message} ({i.suggestion})" for i in errors)
            message = (
                f"{await handler.request(element, instruction, context)}\n"
                f"The element now has layout errors. Fix them: {problems}"
            )
        if await editor.element(slide_id, element_id) == element:
            raise ElementEditFailedError(element_id, reply or "nothing changed")
        return reply

    async def _run(
        self,
        agent: Agent[ElementContext],
        message: str,
        context: ElementContext,
        element_id: str,
        meter: UsageMeter,
    ) -> str:
        try:
            result = await Runner.run(
                agent,
                message,
                context=context,
                run_config=self._run_config,
                max_turns=MAX_TURNS,
            )
        except Exception as error:  # a failed model call is a failed edit, not a server fault
            meter.add_failed(error)
            logger.warning("element_ai_edit_failed", element_id=element_id, exc_info=True)
            raise ElementEditFailedError(element_id, type(error).__name__) from error
        meter.add(result.context_wrapper.usage)
        return str(result.final_output or "")

    def _handler(self, element: Element) -> ElementHandler:
        key = element.type
        if isinstance(element, Image):
            source = element.effective_source
            key = f"image.{source.kind}" if source else "image"
        handler = self._handlers.get(key)
        if handler is None:
            reason = "the picture has no known source" if key == "image" else "no AI edit for it"
            raise ElementNotEditableError(element.id, element.type, reason)
        return handler

    def _context(
        self,
        assets: AssetRepository,
        editor: DeckEditor,
        slide_id: str,
        element: Element,
        theme: ThemeName,
    ) -> ElementContext:
        source = element.effective_source if isinstance(element, Image) else None
        return ElementContext(
            assets=assets,
            editor=editor,
            visuals=self._visuals(assets),
            slide_id=slide_id,
            element_id=element.id,
            theme=theme,
            parent_visual=source.id if source is not None else None,
        )
