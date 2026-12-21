import asyncio
from dataclasses import replace

from decks import limits
from decks.agents.deck.models import SlideBrief
from decks.agents.deck.services.checker import SlideChecker
from decks.agents.deck.services.images import SlideImages
from decks.agents.deck.services.placeholder import SlidePlaceholder
from decks.agents.deck.services.reviewer import SlideReviewer
from decks.agents.usage import UsageMeter
from decks.api.deck.exceptions import StaleDeckRevisionError
from decks.api.publish.exceptions import (
    HoldFixedError,
    HoldNotFoundError,
    PublicationMissingError,
    PublishHeldError,
)
from decks.api.publish.models import DeckReadiness, Hold
from decks.jobs.services import DeckJobs
from decks.models.holds import HoldCode
from decks.models.plan import Plan
from decks.models.review import Publication, ReviewLog, Verdict
from decks.models.slides import Deck, Slide
from decks.repos import ProjectRepositories, Repos
from decks.slides.exceptions import ChromeFailedError, ChromeNotFoundError
from decks.slides.models import Issue, SlideHtml
from decks.slides.pages import DeckPages


class PublishService:
    """Say what stops a publish, get new verdicts and publish the revision that the user saw."""

    def __init__(
        self,
        repositories: ProjectRepositories,
        *,
        jobs: DeckJobs,
        checker: SlideChecker,
        reviewer: SlideReviewer,
        pages: DeckPages,
    ) -> None:
        self._repositories = repositories
        self._jobs = jobs
        self._checker = checker
        self._reviewer = reviewer
        self._pages = pages

    async def readiness(self, project_id: str) -> DeckReadiness:
        repos = await self._repositories.for_project(project_id)
        return await self._readiness(repos, await repos.deck.get())

    async def override(self, project_id: str, hold_id: str) -> DeckReadiness:
        repos = await self._repositories.for_project(project_id)
        deck = await repos.deck.get()
        holds = (await self._readiness(repos, deck)).holds
        hold = next((h for h in holds if h.id == hold_id), None)
        if hold is None:
            raise HoldNotFoundError(hold_id)
        if hold.rule.kind == "fixed":
            raise HoldFixedError(hold.rule.reason, hold.rule.way_forward)
        await repos.review.override(hold_id)
        return await self._readiness(repos, deck)

    async def review(self, project_id: str) -> DeckReadiness:
        """Get a verdict for each slide that has none for its version. No slide is written.

        The caller holds the project lock, so that no slide is paid for twice. While writers
        run, nothing is reviewed: their slides are about to change.
        """
        repos = await self._repositories.for_project(project_id)
        deck = await repos.deck.get()
        if await self._writing(project_id):
            return await self._readiness(repos, deck)
        plan = await repos.plan.get()
        verdicts = (await repos.review.log()).verdicts
        stale = [
            s
            for s in deck.slides
            if Verdict.hash_of(s.html, deck.theme) not in verdicts
            and not self._is_stand_in(plan, s)
        ]
        meter, gate = UsageMeter(), asyncio.Semaphore(limits.REVIEWS_AT_ONCE.value)

        async def review_one(slide: Slide) -> None:
            async with gate:
                await repos.usage.ensure_available(meter.total)
                await self._review_slide(repos, deck, slide, meter)

        try:
            # All run to their end, also when one fails, so that no tokens go uncounted.
            done = await asyncio.gather(*(review_one(s) for s in stale), return_exceptions=True)
        finally:
            await repos.usage.record(meter.total)
        for failure in done:
            if isinstance(failure, BaseException):
                raise failure
        return await self._readiness(repos, await repos.deck.get())

    async def publish(self, project_id: str, revision: int) -> Publication:
        """Publish the deck as the user approved it. The caller holds the project lock."""
        repos = await self._repositories.for_project(project_id)
        deck = await repos.deck.get()
        if revision != deck.revision:
            raise StaleDeckRevisionError(revision, deck.revision)
        deck_hash = Publication.hash_of(deck)
        stored = await repos.review.publication()
        if stored and (stored.revision, stored.deck_hash) == (revision, deck_hash):
            return stored  # already published: never write it twice
        if held := (await self._readiness(repos, deck)).open:
            raise PublishHeldError(
                "; ".join(
                    f"{h.slide_id or 'deck'}: {h.rule.reason} ({h.rule.way_forward})" for h in held
                )
            )
        html = await self._page(repos, deck)
        publication = Publication(revision=revision, deck_hash=deck_hash, html=html)
        try:
            await repos.review.publish(publication)
        except Exception:
            # The write can have happened all the same: read it back, do not send it again.
            if await repos.review.publication() != publication:
                raise
        return publication

    async def publication(self, project_id: str) -> Publication | None:
        repos = await self._repositories.for_project(project_id)
        return await repos.review.publication()

    async def published_page(self, project_id: str) -> str:
        publication = await self.publication(project_id)
        if publication is None:
            raise PublicationMissingError
        return publication.html

    async def _page(self, repos: Repos, deck: Deck) -> str:
        slides = [SlideHtml(text=s.html) for s in deck.slides]
        names = set().union(*(s.asset_names for s in slides))
        images = await SlideImages(repos.assets).uris(names)
        title = (await repos.project.load_info()).name
        return self._pages.render(slides, deck.theme, title=title, images=images)

    async def _review_slide(
        self, repos: Repos, deck: Deck, slide: Slide, meter: UsageMeter
    ) -> None:
        plan, html = await repos.plan.get(), SlideHtml(text=slide.html)
        draft = plan.slide(slide.id)
        words = await self._jobs.words(repos.project_id, slide.id)
        uploads = await repos.assets.uploads()
        directives = (await repos.memory.get()).directives
        brief = (
            SlideBrief.of(plan, draft, uploads, messages=words, directives=directives).review_text
            if draft
            else ""
        )
        images = await SlideImages(repos.assets).uris(html.asset_names)
        try:
            verdict = await self._reviewer.review(
                html, deck.theme, brief, meter=meter, images=images
            )
        except (ChromeFailedError, ChromeNotFoundError):
            return  # no verdict: the hold stays, and the user can override it
        if verdict is not None:
            await repos.review.record(verdict)
            await self._jobs.ask_findings(repos.project_id, slide.id, verdict)

    async def _readiness(self, repos: Repos, deck: Deck) -> DeckReadiness:
        holds: list[Hold] = []
        if await self._writing(repos.project_id):
            holds.append(Hold.of(HoldCode.WRITING))
        log, plan = await repos.review.log(), await repos.plan.get()
        for slide, found in zip(deck.slides, await self._check(repos, deck), strict=True):
            stand_in = self._is_stand_in(plan, slide)
            holds += self._slide_holds(slide, deck, found, log, stand_in=stand_in)
        return DeckReadiness(
            deck.revision, [replace(h, overridden=h.id in log.overrides) for h in holds]
        )

    async def _writing(self, project_id: str) -> bool:
        run = await self._jobs.latest(project_id)
        return run is not None and run.status == "running"

    @staticmethod
    def _is_stand_in(plan: Plan, slide: Slide) -> bool:
        draft = plan.slide(slide.id)
        return draft is not None and SlidePlaceholder.matches(
            slide.html, draft.title, draft.content.summary
        )

    async def _check(self, repos: Repos, deck: Deck) -> list[list[Issue]]:
        """The errors of each slide now: the layout in Chrome, and pictures that are gone."""
        sections = [SlideHtml(text=s.html) for s in deck.slides]
        try:
            checks = await self._checker.check_all(sections, deck.theme)
        except (ChromeFailedError, ChromeNotFoundError) as error:
            unchecked = Issue(code="unchecked", message=str(error), severity="warning")
            checks = [[unchecked] for _ in sections]
        pictures = {u.path.rsplit("/", 1)[-1] for u in await repos.assets.uploads()}
        return [
            found
            + [
                Issue(code="unknown-picture", message=f"assets/{name} is gone")
                for name in sorted(section.asset_names - pictures)
            ]
            for section, found in zip(sections, checks, strict=True)
        ]

    @staticmethod
    def _slide_holds(
        slide: Slide, deck: Deck, found: list[Issue], log: ReviewLog, *, stand_in: bool
    ) -> list[Hold]:
        content = Verdict.hash_of(slide.html, deck.theme)

        def hold(code: HoldCode, detail: str = "") -> Hold:
            return Hold.of(code, slide.id, content=content, detail=detail)

        if stand_in:
            return [hold(HoldCode.PLACEHOLDER)]
        holds = []
        if errors := [i.message for i in found if i.is_error]:
            holds.append(hold(HoldCode.LAYOUT, "; ".join(errors)))
        if any(i.code == "unchecked" for i in found):
            holds.append(hold(HoldCode.UNCHECKED))
        verdict = log.verdicts.get(content)
        if verdict is None:
            holds.append(hold(HoldCode.NO_VERDICT))
        elif not verdict.passed:
            problems = "; ".join(f"{f.where}: {f.problem}" for f in verdict.blocking)
            holds.append(hold(HoldCode.FINDINGS, problems))
        return holds
