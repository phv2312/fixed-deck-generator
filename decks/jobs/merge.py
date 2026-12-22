"""Put the slides of a finished run into the deck."""

from decks.agents.deck.services.generator import DeckGenerator
from decks.agents.deck.services.writer import SlideWriter
from decks.jobs.models import ORCHESTRATOR, Question, Run
from decks.jobs.repos import JobStores
from decks.models.slides import Deck
from decks.repos import Repos
from decks.slides.exceptions import ChromeFailedError

KEPT_QUESTION = "Bạn đã sửa slide {slide_id} trong lúc viết lại, nên bản của bạn được giữ. Đổi ý?"


class DeckMerge:
    """Commit the slides of a run, but keep what was changed while the run wrote."""

    def __init__(self, run: Run, repos: Repos, writer: SlideWriter, stores: JobStores) -> None:
        self._run = run
        self._repos = repos
        self._writer = writer
        self._stores = stores

    async def commit(self) -> None:
        plan = await self._repos.plan.get()
        current = await self._repos.deck.find()
        unmerged = [t for t in self._run.slides if t.made and not t.merged]
        if unmerged:
            theme = plan.effective_theme
            made = Deck(theme=theme, slides=[t.made.slide for t in unmerged if t.made])
            current = current or Deck(theme=theme, slides=[])
            self._run.kept = made.edited_in(current, self._run.base)
            deck = made.keeping(current, self._run.kept, [s.id for s in plan.slides])
            await self._repos.deck.commit(deck)
            for task in unmerged:
                task.merged = True
            for slide_id in self._run.kept:
                text = KEPT_QUESTION.format(slide_id=slide_id)
                question = Question(text=text, slide_id=slide_id)
                await self._stores.questions.ask(self._run.project_id, question)
            if self._run.theme not in (None, theme):  # the theme changed during the run
                await self._recheck(deck)
        await self._repos.project.set_phase(await self._repos.deck.resting_phase())

    async def _recheck(self, deck: Deck) -> None:
        """Check every slide in the new theme, and report what is wrong."""
        try:
            report = await DeckGenerator(self._repos, self._writer).check(deck.slides, deck.theme)
        except ChromeFailedError as error:  # the deck is saved: the run did not fail
            found = [("deck", "unchecked", f"not checked in the new theme: {error}")]
        else:
            found = [
                (i.slide_id, i.code, f"in the new theme: {i.message}")
                for i in report.issues
                if i.severity == "error"
            ]
        for slide_id, code, message in found:
            await self._stores.inbox.post(
                self._run.project_id,
                ORCHESTRATOR,
                key=f"{self._run.id}:theme:{slide_id}:{code}",
                body=f"{slide_id} needs_orchestrator: {message}",
            )
