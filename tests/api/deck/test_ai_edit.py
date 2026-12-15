from collections.abc import Callable
from pathlib import Path

import pytest
from agents import RunConfig
from agents.testing import ScriptedModel, assistant_message, function_call
from agents.usage import Usage
from fastapi import FastAPI
from httpx import AsyncClient
from openai.types.responses.response_usage import InputTokensDetails, OutputTokensDetails

from decks.agents.element.services import ElementAiEditor
from decks.container import Container
from decks.models.chart import ChartSpec
from decks.models.elements import Chart, Image, ImageSource, Table, Text
from decks.models.slides import Deck, Slide
from decks.models.theme import FONT, THEMES
from decks.models.usage import TokenUsage
from decks.visuals.models import VisualManifest, VisualResult
from decks.visuals.service import VisualService

TABLE = Table(
    id="tb1",
    x=64,
    y=150,
    w=1152,
    h=162,
    rows=[["Head", "Score"], ["CTC", "12"], ["RNN-T", "14"]],
    font_size=18,
    row_height=54,
    col_widths=[0.5, 0.5],
    align=["left", "right"],
    highlight_row=1,
)
CHART = Chart(
    id="ch1",
    x=64,
    y=150,
    w=600,
    h=300,
    spec=ChartSpec(
        type="column", categories=["Q1", "Q2"], series={"Sales": [3, 5], "Cost": [1, 2]}
    ),
)
TEXT = Text(id="t1", x=64, y=40, w=600, h=60, text="Title")
SVG = '<svg viewBox="0 0 1152 396"><rect width="10" height="10"/></svg>'
URL = "/api/v1/projects/{}/deck"
PER_CALL = Usage(
    requests=1,
    input_tokens=100,
    input_tokens_details=InputTokensDetails(cached_tokens=40, cache_write_tokens=0),
    output_tokens=20,
    output_tokens_details=OutputTokensDetails(reasoning_tokens=0),
    total_tokens=120,
)


class FakeVisuals(VisualService):
    @property
    def available(self) -> bool:
        return True

    async def save(self, kind, alt, svg, theme, parent=None) -> VisualResult:  # noqa: ANN001
        manifest = VisualManifest(id="v2", kind=kind, alt=alt, theme=theme, parent=parent)
        await self._assets.save(manifest, svg, b"png")
        return VisualResult(ok=True, id="v2", path="assets/v2.png", alt=alt)


@pytest.fixture
def install(app: FastAPI) -> Callable[[list], None]:
    container: Container = app.state.container

    def use(script: list) -> None:
        model = ScriptedModel(script)
        editor = ElementAiEditor(
            RunConfig(model=model, tracing_disabled=True),
            visuals=FakeVisuals,
        )
        container.__dict__["element_ai"] = editor

    return use


@pytest.fixture
async def project(client: AsyncClient, app: FastAPI) -> str:
    created = (await client.post("/api/v1/projects", json={"name": "Deck"})).json()
    picture = Image(
        id="im1",
        x=0,
        y=0,
        w=300,
        h=200,
        src="/projects/x/assets/v1.png",
        source=ImageSource(kind="visual", id="v1"),
    )
    plain = Image(id="im2", x=0, y=0, w=300, h=200, src="https://x/y.png")
    slide = Slide(
        id="p1", family="body", kind="table", elements=[TEXT, TABLE, CHART, picture, plain]
    )
    deck = Deck(revision=1, theme="green", palette=THEMES["green"], font=FONT, slides=[slide])
    repos = await app.state.container.repositories.for_project(created["id"])
    await repos.deck.save(deck)
    await repos.assets.save(
        VisualManifest(id="v1", kind="diagram", alt="a", theme="green"), SVG, b"p"
    )
    return created["id"]


async def ai_edit(client: AsyncClient, project: str, element: str, text: str = "do it") -> dict:
    url = f"{URL.format(project)}/slides/0/elements/{element}/ai-edit"
    response = await client.post(url, json={"instruction": text})
    return {"status": response.status_code, **response.json()}


async def read(client: AsyncClient, project: str) -> dict:
    return (await client.get(URL.format(project))).json()


def props(deck: dict, element_id: str) -> dict:
    return next(e for e in deck["slides"][0]["elements"] if e["id"] == element_id)["props"]


def insert(index: int, cells: list[str]) -> list:
    return [
        [function_call("read_table", {}, call_id="a")],
        [function_call("insert_row", {"index": index, "cells": cells}, call_id="b")],
        [assistant_message("added a row")],
    ]


async def test_one_ai_edit_saves_every_tool_change(
    client: AsyncClient, project: str, install: Callable[[list], None]
) -> None:
    script = insert(2, ["A", "1"])
    script.insert(
        2, [function_call("update_cell", {"row": 1, "col": 0, "text": "CTC2"}, call_id="c")]
    )
    install(script)

    body = await ai_edit(client, project, "tb1")

    assert body["status"] == 200
    after = props(await read(client, project), "tb1")
    assert after["rows"] == [["Head", "Score"], ["CTC2", "12"], ["A", "1"], ["RNN-T", "14"]]
    assert after["highlight_row"] == 2  # the highlight stays on RNN-T


async def test_the_box_of_the_element_does_not_change(
    client: AsyncClient, project: str, install: Callable[[list], None]
) -> None:
    install(insert(1, ["A", "1"]))

    await ai_edit(client, project, "tb1")

    table = props(await read(client, project), "tb1")
    assert (table["x"], table["y"], table["w"]) == (64, 150, 1152)


async def test_an_edit_that_changes_nothing_is_refused_and_leaves_no_step(
    client: AsyncClient, project: str, install: Callable[[list], None]
) -> None:
    install([[assistant_message("I cannot sort by magic")]])

    body = await ai_edit(client, project, "tb1")

    assert body["status"] == 422
    assert body["code"] == "ElementEditFailedError"
    assert "cannot sort" in body["message"]
    assert (await read(client, project))["revision"] == 1


async def test_a_run_that_breaks_after_a_save_restores_the_deck(
    client: AsyncClient, project: str, install: Callable[[list], None]
) -> None:
    install(insert(1, ["A", "1"])[:2])  # the script ends before the reply

    body = await ai_edit(client, project, "tb1")

    assert (body["status"], body["code"]) == (422, "ElementEditFailedError")

    deck = await read(client, project)
    assert props(deck, "tb1")["rows"] == TABLE.rows
    assert deck["revision"] == 1  # the client's next edit is not stale


async def test_other_kinds_of_element_are_refused(
    client: AsyncClient, project: str, install: Callable[[list], None]
) -> None:
    install([])

    text = await ai_edit(client, project, "t1")
    plain = await ai_edit(client, project, "im2")

    assert (text["status"], text["code"]) == (422, "ElementNotEditableError")
    assert plain["status"] == 422
    assert "no known source" in plain["message"]


async def test_missing_element_and_slide_give_404(
    client: AsyncClient, project: str, install: Callable[[list], None]
) -> None:
    install([])

    missing = await ai_edit(client, project, "nope")
    url = f"{URL.format(project)}/slides/9/elements/tb1/ai-edit"
    slide = await client.post(url, json={"instruction": "x"})

    assert missing["status"] == 404
    assert slide.status_code == 404


async def test_a_stale_revision_gives_409(
    client: AsyncClient, project: str, install: Callable[[list], None]
) -> None:
    install([])
    url = f"{URL.format(project)}/slides/0/elements/tb1/ai-edit"

    response = await client.post(url, json={"instruction": "x", "base_revision": 0})

    assert response.status_code == 409


async def test_the_chart_agent_keeps_one_series_for_a_doughnut(
    client: AsyncClient, project: str, install: Callable[[list], None]
) -> None:
    two = {
        "type": "doughnut",
        "categories": ["Q1", "Q2"],
        "series": [{"name": "Sales", "values": [3, 5]}, {"name": "Cost", "values": [1, 2]}],
    }
    one = {**two, "series": [two["series"][0]]}
    install(
        [
            [function_call("read_chart", {}, call_id="a")],
            [function_call("set_chart", two, call_id="b")],
            [function_call("set_chart", one, call_id="c")],
        ]
    )

    body = await ai_edit(client, project, "ch1")

    assert body["status"] == 200
    chart = props(await read(client, project), "ch1")
    assert chart["spec"]["type"] == "doughnut"
    assert chart["spec"]["series"] == {"Sales": [3, 5]}
    assert chart["x"] == 64


async def test_the_picture_is_drawn_again_and_the_source_moves(
    client: AsyncClient, app: FastAPI, project: str, install: Callable[[list], None]
) -> None:
    install(
        [
            [function_call("save_image", {"svg": SVG, "alt": "bigger"}, call_id="a")],
        ]
    )

    body = await ai_edit(client, project, "im1", "make it bigger")

    assert body["status"] == 200
    picture = props(await read(client, project), "im1")
    assert picture["source"] == {"kind": "visual", "id": "v2"}
    assert picture["src"] == "assets/v2.png"
    repos = await app.state.container.repositories.for_project(project)
    assert (await repos.assets.manifest("v2")).parent == "v1"  # ty: ignore[possibly-missing-attribute]
    assert await repos.assets.manifest("v1") is not None


async def test_a_picture_that_nothing_uses_is_removed(
    client: AsyncClient, app: FastAPI, project: str, install: Callable[[list], None], tmp_path: Path
) -> None:
    repos = await app.state.container.repositories.for_project(project)
    await repos.assets.save(
        VisualManifest(id="v7", kind="diagram", alt="old", theme="green", parent="v1"), SVG, b"p"
    )
    install([[function_call("save_image", {"svg": SVG, "alt": "x"}, call_id="a")]])

    await ai_edit(client, project, "im1")

    assert await repos.assets.manifest("v7") is None
    assert await repos.assets.manifest("v1") is not None


async def test_slide_html_inlines_an_asset(client: AsyncClient, app: FastAPI, project: str) -> None:
    repos = await app.state.container.repositories.for_project(project)
    deck = await repos.deck.get()
    slide = deck.slides[0].updated("im1", {"src": "assets/v1.png"})
    await repos.deck.save(deck.with_slide(0, slide))

    page = await client.get(f"{URL.format(project)}/slides/0/html")

    assert "data:image/png;base64,cA==" in page.text


async def test_an_ai_edit_stores_its_tokens(
    client: AsyncClient, project: str, install: Callable[[list], None], app: FastAPI
) -> None:
    model = ScriptedModel(insert(2, ["A", "1"]), default_usage=PER_CALL)
    container: Container = app.state.container
    container.__dict__["element_ai"] = ElementAiEditor(
        RunConfig(model=model, tracing_disabled=True), visuals=FakeVisuals
    )

    assert (await ai_edit(client, project, "tb1"))["status"] == 200

    repos = await container.repositories.for_project(project)
    used = (await repos.usage.get()).used
    assert (used.requests, used.input, used.cached_input, used.output) == (3, 300, 120, 60)


async def test_an_ai_edit_is_blocked_when_the_budget_is_used_up(
    client: AsyncClient, project: str, install: Callable[[list], None], app: FastAPI
) -> None:
    install(insert(2, ["A", "1"]))
    repos = await app.state.container.repositories.for_project(project)
    await repos.usage.set_budget(10)
    await repos.usage.add(TokenUsage(input=10, requests=1))

    body = await ai_edit(client, project, "tb1")

    assert (body["status"], body["code"]) == (409, "TokenBudgetExceededError")
    assert props(await read(client, project), "tb1")["rows"][-1] == ["RNN-T", "14"]
