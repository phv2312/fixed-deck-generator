import re

from agents import Agent, RunConfig, Runner
from agents.exceptions import AgentsException
from agents.items import TResponseInputItem

from decks.agents.element.prompts import ElementPrompts
from decks.agents.exceptions import ElementEditFailedError
from decks.agents.usage import BudgetCheck, UsageMeter
from decks.slides.models import Issue, SlideHtml
from decks.slides.validator import SlideValidator

ELEMENT_MAX_TURNS = 1  # one answer for each try
ELEMENT_MAX_ATTEMPTS = 2  # the first try and one retry with the issues
ERROR_DETAIL_CHARS = 120

_FENCE = re.compile(r"^```[a-zA-Z]*\s*|\s*```$")
_TAG = re.compile(r"^\s*<[a-zA-Z]")
_SECTION_TAG = re.compile(r"^\s*<section\b", re.IGNORECASE)
# The wrapper has no title or takeaway rule, so only the rules of the fragment remain.
_WRAPPER = '<section class="slide tint">{}</section>'


class ElementAiEditor:
    """Change one element of a slide with an instruction. The model returns its new HTML.

    The result passes the static rules of the slide contract. The server does not read the DOM:
    the client puts the new fragment where the old element was.
    """

    def __init__(
        self,
        agent: Agent[None],
        run_config: RunConfig,
        validator: SlideValidator,
        *,
        prompts: ElementPrompts | None = None,
    ) -> None:
        self._agent = agent
        self._run_config = run_config
        self._validator = validator
        self._prompts = prompts or ElementPrompts()

    async def edit(
        self,
        outer_html: str,
        instruction: str,
        slide_context: str,
        *,
        meter: UsageMeter,
        budget_check: BudgetCheck | None = None,
    ) -> str:
        """The new ``outer_html`` of the element. Raise ``ElementEditFailedError`` on failure."""
        messages: str | list[TResponseInputItem] = self._prompts.request(
            outer_html=outer_html, instruction=instruction, slide_context=slide_context
        )
        cause = "no valid element"
        whole = _SECTION_TAG.match(outer_html) is not None  # the client edits the whole slide
        for _ in range(ELEMENT_MAX_ATTEMPTS):
            if budget_check is not None:
                await budget_check()
            try:
                result = await Runner.run(
                    self._agent,
                    messages,
                    run_config=self._run_config,
                    max_turns=ELEMENT_MAX_TURNS,
                )
            except AgentsException as error:
                meter.add_failed(error)
                raise ElementEditFailedError(type(error).__name__) from error
            meter.add(result.context_wrapper.usage)
            fragment = _FENCE.sub("", str(result.final_output or "").strip()).strip()
            issues = self._issues(fragment, whole=whole)
            if not issues:
                return fragment
            cause = "; ".join(i.message for i in issues)[:ERROR_DETAIL_CHARS]
            retry: TResponseInputItem = {"role": "user", "content": self._prompts.retry(issues)}
            messages = [*result.to_input_list(), retry]
        raise ElementEditFailedError(cause)

    def _issues(self, fragment: str, *, whole: bool = False) -> list[Issue]:
        if whole:  # the element is the slide: the rules of the whole slide hold
            if _SECTION_TAG.match(fragment) is None:
                return [
                    Issue(code="fragment", message="return the whole <section> and nothing else")
                ]
            return [i for i in self._validator.check(SlideHtml(text=fragment)) if i.is_error]
        if not _TAG.match(fragment) or "<section" in fragment.lower():
            return [Issue(code="fragment", message="return one HTML element and nothing else")]
        found = self._validator.check(SlideHtml(text=_WRAPPER.format(fragment)))
        return [i for i in found if i.is_error and i.code != "root"]
