"""Helpers that the examples share. Run an example from the repository root, for example:

    uv run python -m examples.build_deck_from_plan

Every example writes to ``examples/out/``. That folder is ignored by git.
"""

import base64
import mimetypes
from pathlib import Path

from pydantic import SecretStr

from decks.agents.catalog import SlideCatalog
from decks.agents.deck.services.fallback import SlideFallback
from decks.builders.templates import TemplateLibrary
from decks.container import Container
from decks.models.elements import Image, Text
from decks.models.plan import ContentBlock, ContentSeries, Plan, PlannedSlide
from decks.models.slides import Deck
from decks.render.htmldoc.services import HtmlRenderer
from decks.repos import Repos
from decks.settings import AzureOpenAISettings, Settings

OUT = Path(__file__).parent / "out"
PROJECT_ID = "example"


def make_settings(*, needs_model: bool) -> Settings:
    """Settings of the examples. The offline ones need no Azure credentials."""
    azure = (
        None
        if needs_model
        else AzureOpenAISettings(
            endpoint="http://offline.invalid",
            api_key=SecretStr("offline"),
            api_version="offline",
            deployment="offline",
        )
    )
    settings = Settings() if azure is None else Settings(azure=azure)
    settings.projects_root = OUT / "projects"
    return settings


async def fresh_project(container: Container, project_id: str = PROJECT_ID) -> Repos:
    """Create an empty project. A project with the same id is deleted first."""
    if project_id in await container.repositories.ids():
        await container.repositories.delete(project_id)
    return await container.repositories.create(project_id, project_id.title())


def sample_plan() -> Plan:
    """An approved plan of four slides: a title, a bullet list, a table and a chart."""
    return Plan(
        approved=True,
        theme="green",
        meta={"audience": "board", "slide_count": "4"},
        slides=[
            PlannedSlide(
                id="p1",
                kind="title",
                purpose="open the deck",
                title="Annual review 2025",
                content=ContentBlock(summary="Results and outlook for the board."),
            ),
            PlannedSlide(
                id="p2",
                kind="content",
                purpose="state the headline results",
                title="Revenue grew 42% in 2025",
                content=ContentBlock(
                    points=["Revenue reached 12.4M", "Churn fell to 3%", "Two new markets opened"]
                ),
            ),
            PlannedSlide(
                id="p3",
                kind="table",
                purpose="compare the regions",
                title="Every region grew",
                content=ContentBlock(
                    rows=[
                        ["Region", "2024", "2025"],
                        ["EMEA", "4.1", "5.6"],
                        ["APAC", "2.2", "3.4"],
                        ["Americas", "2.5", "3.4"],
                    ]
                ),
            ),
            PlannedSlide(
                id="p4",
                kind="exhibit",
                purpose="show the quarterly trend",
                title="Growth sped up in every quarter",
                content=ContentBlock(
                    categories=["Q1", "Q2", "Q3", "Q4"],
                    series=[ContentSeries(name="Revenue (M)", values=[2.1, 2.8, 3.4, 4.1])],
                ),
            ),
        ],
    )


async def seed_offline_deck(repos: Repos) -> Deck:
    """Save ``sample_plan`` and a deck of the slide templates, with no model call.

    Use it to try an edit without the cost of a real build. The ids of the slides are the ids of
    the plan: ``p1`` to ``p4``.
    """
    plan = sample_plan()
    library = TemplateLibrary()
    templates = ("title", "content", "table", "exhibit")
    slides = [library.slide(t, draft.id) for t, draft in zip(templates, plan.slides, strict=True)]
    await repos.plan.save(plan)
    deck = Deck.from_plan(plan, slides, 0)
    await repos.deck.commit(deck)
    await repos.project.set_phase("generated")
    return await repos.deck.get()


async def seed_picture_deck(repos: Repos, image_path: str, title: str) -> Deck:
    """Save a plan and a deck of one ``figure`` slide that shows the picture. No model call."""
    plan = Plan(
        approved=True,
        theme="green",
        meta={"audience": "board", "slide_count": "1"},
        slides=[
            PlannedSlide(
                id="p1",
                kind="figure",
                purpose="show the picture",
                title=title,
                content=ContentBlock(summary=title, image=image_path),
            )
        ],
    )
    built = SlideFallback(SlideCatalog()).build(plan.slides[0])
    if built.slide is None:
        raise RuntimeError(built.warnings)
    await repos.plan.save(plan)
    await repos.deck.commit(Deck.from_plan(plan, [built.slide], 0))
    return await repos.deck.get()


def texts(deck: Deck) -> dict[str, list[str]]:
    """The text of every slide, by slide id."""
    return {s.id: [e.text for e in s.flat if isinstance(e, Text) and e.text] for s in deck.slides}


async def export_html(repos: Repos, name: str) -> Path:
    """Write the deck as one HTML page to ``examples/out/<name>.html`` and return the path.

    The pictures of the project (``assets/v1.png``, ``assets/u1.png``) are embedded in the page.
    """
    deck = await repos.deck.get()
    images: dict[str, str] = {}
    for slide in deck.slides:
        for element in slide.flat:
            if isinstance(element, Image) and await repos.assets.exists(element.src):
                data = base64.b64encode(await repos.assets.read(element.src)).decode()
                images[element.src] = f"data:{mimetypes.guess_type(element.src)[0]};base64,{data}"
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.html"
    path.write_text(HtmlRenderer(deck, images=images, read_files=False).document(), "utf-8")
    return path
