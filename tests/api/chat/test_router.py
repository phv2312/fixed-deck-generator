import inspect
from collections.abc import AsyncIterator, Awaitable, Callable

from fastapi import FastAPI
from fastapi.routing import APIRoute
from httpx import AsyncClient
from pydantic_ai.messages import ModelMessage

from decks.agents.models import Done, QuestionEvent, RunStarted, StreamEvent, Token
from decks.api.chat import router as chat
from decks.api.chat.deps import get_runner
from tests.api.chat.conftest import (
    QUESTION_ARGS,
    SVG,
    ScriptedRunner,
    assistant,
    call,
    output,
    user,
)

WriteChat = Callable[[str, list[ModelMessage]], Awaitable[None]]


def parse_sse(text: str) -> list[tuple[str, str]]:
    pairs = []
    for frame in filter(None, text.split("\n\n")):
        event_line, data_line = frame.split("\n")
        pairs.append((event_line.removeprefix("event: "), data_line.removeprefix("data: ")))
    return pairs


async def test_send_streams_one_sse_frame_per_event(
    client: AsyncClient, project: str, runner: ScriptedRunner
) -> None:
    runner.events = [
        RunStarted(agent="interview", phase="draft"),
        Token(text="Hello"),
        QuestionEvent(question="Who?", options=["A", "B"]),
        Done(),
    ]
    response = await client.post(f"/api/v1/projects/{project}/chat", json={"message": " hi "})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["x-accel-buffering"] == "no"
    assert response.headers["x-request-id"]
    frames = parse_sse(response.text)
    assert [name for name, _ in frames] == ["run_started", "token", "question", "done"]
    assert frames[1][1] == '{"type":"token","text":"Hello"}'
    assert runner.queries == ["hi"]


async def test_send_to_unknown_project_is_404(client: AsyncClient, runner: ScriptedRunner) -> None:
    response = await client.post("/api/v1/projects/missing/chat", json={"message": "hi"})
    assert response.status_code == 404
    assert response.json()["code"] == "ProjectNotFoundError"


async def test_send_rejects_an_empty_message(client: AsyncClient, project: str) -> None:
    response = await client.post(f"/api/v1/projects/{project}/chat", json={"message": "   "})
    assert response.status_code == 422


async def test_history_of_a_new_project_is_empty(client: AsyncClient, project: str) -> None:
    response = await client.get(f"/api/v1/projects/{project}/chat")
    assert response.json() == {"messages": [], "running": False, "pending_question": None}


async def test_history_lists_messages_tool_calls_and_the_pending_question(
    client: AsyncClient, project: str, write_chat: WriteChat
) -> None:
    await write_chat(
        project,
        [
            user("Make a deck"),
            call("c1", "make_picture", {"svg": SVG}),
            output("c1", "saved"),
            call("c2", "ask_user_question", QUESTION_ARGS),
            output("c2", "question='Who is the deck for?'"),
        ],
    )
    body = (await client.get(f"/api/v1/projects/{project}/chat")).json()
    assert [m["role"] for m in body["messages"]] == ["user", "assistant"]
    tools = body["messages"][1]["tool_calls"]
    assert [(t["id"], t["status"], t["duration_ms"]) for t in tools] == [
        ("c1", "done", None),
        ("c2", "done", None),
    ]
    question = body["pending_question"]
    assert question["question"] == "Who is the deck for?"
    assert question["options"] == ["Students", "ML engineers"]
    assert body["messages"][1]["question"] == question


async def test_history_clears_the_question_after_the_answer(
    client: AsyncClient, project: str, write_chat: WriteChat
) -> None:
    await write_chat(
        project,
        [
            user("Make a deck"),
            call("c1", "ask_user_question", QUESTION_ARGS),
            output("c1", "q"),
            user("Students"),
            assistant("Thanks."),
        ],
    )
    body = (await client.get(f"/api/v1/projects/{project}/chat")).json()
    assert [m["role"] for m in body["messages"]] == ["user", "assistant", "user", "assistant"]
    assert body["pending_question"] is None


def test_every_route_is_documented() -> None:
    for route in chat.router.routes:
        assert isinstance(route, APIRoute)
        docstring = inspect.cleandoc(route.endpoint.__doc__ or "")
        assert route.summary, route.path
        assert route.description, route.path
        assert route.description != docstring, route.path
        assert route.responses, route.path


async def test_lock_is_held_until_the_stream_ends(
    client: AsyncClient, app: FastAPI, project: str
) -> None:
    codes: list[int] = []

    class DeletingRunner(ScriptedRunner):
        async def _yield(self) -> AsyncIterator[StreamEvent]:
            codes.append((await client.delete(f"/api/v1/projects/{project}")).status_code)
            yield Done()

    app.dependency_overrides[get_runner] = lambda: DeletingRunner([])
    await client.post(f"/api/v1/projects/{project}/chat", json={"message": "hi"})
    assert codes == [409]
    assert (await client.delete(f"/api/v1/projects/{project}")).status_code == 204
