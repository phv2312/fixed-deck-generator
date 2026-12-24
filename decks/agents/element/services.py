from pydantic_ai import Agent
from pydantic_ai.exceptions import OutputRetriesExceeded
from pydantic_ai.usage import RunUsage

from decks import limits
from decks.agents.element.factories import SECTION_TAG, ElementEdit
from decks.agents.element.prompts import ElementPrompts
from decks.agents.exceptions import ElementEditFailedError, ModelRunError
from decks.agents.usage import BudgetCheck, RunTokens, UsageMeter


class ElementAiEditor:
    """Change one element of a slide with an instruction. The model returns its new HTML.

    The server does not read the DOM:
    the client puts the new fragment where the old element was.
    """

    def __init__(
        self,
        agent: Agent[ElementEdit, str],
        *,
        prompts: ElementPrompts | None = None,
    ) -> None:
        self._agent = agent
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
        request = self._prompts.request(
            outer_html=outer_html, instruction=instruction, slide_context=slide_context
        )
        check = ElementEdit(
            whole=SECTION_TAG.match(outer_html) is not None,  # the client edits the whole slide
            budget_check=budget_check,
        )
        usage = RunUsage()  # of all tries, also of a run that fails
        try:
            result = await self._agent.run(request, deps=check, usage=usage)
        except ModelRunError as error:
            rejected = isinstance(error.__cause__, OutputRetriesExceeded) and check.problem
            cause = check.problem[: limits.ERROR_DETAIL_CHARS.value] if rejected else error.kind
            raise ElementEditFailedError(cause) from error
        finally:
            meter.add(RunTokens.of(usage))
        return result.output
