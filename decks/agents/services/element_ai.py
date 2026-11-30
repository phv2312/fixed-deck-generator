"""Edit one element with a small agent. Each kind of element has one handler."""

import logging
from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import ClassVar

from agents import Agent, RunConfig, Runner
from agents.models.interface import Model

from decks.agents.context import ElementContext
from decks.agents.exceptions import (
    ElementEditFailedError,
    ElementNotEditableError,
)
from decks.agents.prompts import AgentPrompts
from decks.agents.repos import Repos
from decks.agents.services.checker import DeckChecker
from decks.agents.services.deck_editor import DeckEditor
from decks.agents.tools.element import CHART_TOOLS, IMAGE_TOOLS, TABLE_TOOLS, stop_when_saved
from decks.models.elements import Element, Image
from decks.models.theme import DEFAULT_THEME
from decks.visuals.models import PICTURE_SIZE
from decks.visuals.prompts import VisualPromptBuilder
from decks.visuals.service import VisualService

logger = logging.getLogger(__name__)
MAX_TURNS = 8  # model calls of one run
MAX_FIX_ROUNDS = 2  # extra runs that fix layout errors of the element


class ElementHandler(ABC):
    """Edit one kind of element: its agent, its checks and its request text."""

    KEY: ClassVar[str]

    def __init__(self, prompts: AgentPrompts, model: str | Model | None) -> None:
        self._prompts = prompts
        self._model = model

    @abstractmethod
    def agent(self) -> Agent[ElementContext]:
        """Return the agent that edits this kind of element."""

    def check(self, element: Element, context: ElementContext) -> None:
        """Raise ``ElementNotEditableError`` when the element cannot be edited now."""
        return None

    def request(self, element: Element, instruction: str, context: ElementContext) -> str:
        """Return the input text of the agent."""
        return f"Instruction: {instruction}"


class TableHandler(ElementHandler):
    """Edit the rows of a table."""

    KEY = "table"

    def agent(self) -> Agent[ElementContext]:
        """Return the table agent. It ends when it replies."""
        return Agent[ElementContext](
            name="edit-table",
            instructions=self._prompts.element("table"),
            tools=list(TABLE_TOOLS),
            model=self._model,
        )


class ChartHandler(ElementHandler):
    """Edit the spec of a chart."""

    KEY = "chart"

    def agent(self) -> Agent[ElementContext]:
        """Return the chart agent. It ends when ``set_chart`` saves."""
        return Agent[ElementContext](
            name="edit-chart",
            instructions=self._prompts.element("chart"),
            tools=list(CHART_TOOLS),
            tool_use_behavior=stop_when_saved,
            model=self._model,
        )


class VisualImageHandler(ElementHandler):
    """Edit a picture that the visual agent drew, by drawing its SVG again."""

    KEY = "image.visual"

    def __init__(
        self,
        prompts: AgentPrompts,
        model: str | Model | None,
        visual_prompts: VisualPromptBuilder | None = None,
    ) -> None:
        super().__init__(prompts, model)
        self._visual_prompts = visual_prompts or VisualPromptBuilder()

    def agent(self) -> Agent[ElementContext]:
        """Return the picture agent. It ends when ``save_image`` saves."""
        return Agent[ElementContext](
            name="edit-image",
            instructions=self._prompts.element(
                "image", visual=self._visual_prompts.system("diagram")
            ),
            tools=list(IMAGE_TOOLS),
            tool_use_behavior=stop_when_saved,
            model=self._model,
        )

    def check(self, element: Element, context: ElementContext) -> None:
        """Need Chrome, and the SVG of the picture."""
        if not context.visuals.available:
            raise ElementNotEditableError(element.id, element.type, "Chrome is not installed")
        if context.parent_visual is None or context.repos.assets.svg(context.parent_visual) is None:
            raise ElementNotEditableError(
                element.id, element.type, "the SVG of the picture is missing"
            )

    def request(self, element: Element, instruction: str, context: ElementContext) -> str:
        """Return the frame, the instruction and the current SVG."""
        width, height = PICTURE_SIZE
        svg = context.repos.assets.svg(context.parent_visual or "")
        return (
            f'use viewBox="0 0 {width} {height}"\ninstruction: {instruction}\ncurrent SVG:\n{svg}'
        )


class ElementAiEditor:
    """Run the agent of an element on one instruction.

    It writes to the deck through the tools, one commit for each call. The caller records one
    undo step around the whole run. It raises when the element is left as it was.
    """

    def __init__(
        self,
        model: str | Model | None = None,
        run_config: RunConfig | None = None,
        *,
        visuals: Callable[[Repos], VisualService] = lambda repos: VisualService(repos.assets),
        prompts: AgentPrompts | None = None,
    ) -> None:
        prompts = prompts or AgentPrompts()
        self._run_config = run_config or RunConfig()
        self._visuals = visuals
        handlers = (
            TableHandler(prompts, model),
            ChartHandler(prompts, model),
            VisualImageHandler(prompts, model),
        )
        self._handlers = {h.KEY: h for h in handlers}

    async def edit(self, repos: Repos, slide_id: str, element_id: str, instruction: str) -> str:
        """Change the element as ``instruction`` says. Return the reply of the agent."""
        editor = DeckEditor(repos, DeckChecker())
        element = editor.element(slide_id, element_id)
        handler = self._handler(element)
        context = self._context(repos, editor, slide_id, element)
        handler.check(element, context)
        agent = handler.agent()
        message = handler.request(element, instruction, context)
        reply = ""
        # Only the errors that the edit brings are the agent's to fix.
        known = {i.code for i in editor.element_issues(slide_id, element_id)}
        for _ in range(1 + MAX_FIX_ROUNDS):
            reply = await self._run(agent, message, context, element_id)
            issues = editor.element_issues(slide_id, element_id)
            errors = [i for i in issues if i.severity == "error" and i.code not in known]
            if not errors:
                break
            problems = "; ".join(f"{i.code}: {i.message} ({i.suggestion})" for i in errors)
            message = (
                f"{handler.request(element, instruction, context)}\n"
                f"The element now has layout errors. Fix them: {problems}"
            )
        if editor.element(slide_id, element_id) == element:
            raise ElementEditFailedError(element_id, reply or "nothing changed")
        return reply

    async def _run(
        self, agent: Agent[ElementContext], message: str, context: ElementContext, element_id: str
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
            logger.warning("element AI edit failed", exc_info=True)
            raise ElementEditFailedError(element_id, type(error).__name__) from error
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
        self, repos: Repos, editor: DeckEditor, slide_id: str, element: Element
    ) -> ElementContext:
        plan = repos.plan.load()
        source = element.effective_source if isinstance(element, Image) else None
        return ElementContext(
            repos=repos,
            editor=editor,
            visuals=self._visuals(repos),
            slide_id=slide_id,
            element_id=element.id,
            theme=plan.theme if plan is not None else DEFAULT_THEME,
            parent_visual=source.id if source is not None else None,
        )
