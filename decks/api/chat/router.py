from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from decks.api.chat.deps import ChatHistoryServiceDep, ChatTurnServiceDep
from decks.api.chat.openapi.descriptions import ChatDocs
from decks.api.chat.openapi.responses import ChatResponses
from decks.api.chat.payloads import (
    ChatHistoryResponse,
    ChatMessageCreate,
    ServerSentEvents,
)
from decks.api.deps import ProjectLock
from decks.api.projects.payloads import ProjectId

router = APIRouter()

STREAM_HEADERS = {
    "Cache-Control": "no-cache",
    "X-Accel-Buffering": "no",
    "Connection": "keep-alive",
}


@router.post(
    "/{project_id}/chat",
    summary=ChatDocs.SEND.summary,
    description=ChatDocs.SEND.description,
    response_class=StreamingResponse,
    responses=ChatResponses.SEND,
    dependencies=[ProjectLock],
)
async def send_chat_message(
    project_id: ProjectId, body: ChatMessageCreate, turns: ChatTurnServiceDep
) -> StreamingResponse:
    events = await turns.start(project_id, body.message)
    return StreamingResponse(
        ServerSentEvents(events), media_type="text/event-stream", headers=STREAM_HEADERS
    )


@router.get(
    "/{project_id}/chat",
    summary=ChatDocs.HISTORY.summary,
    description=ChatDocs.HISTORY.description,
    response_model=ChatHistoryResponse,
    responses=ChatResponses.HISTORY,
)
async def read_chat_history(
    project_id: ProjectId, chat: ChatHistoryServiceDep
) -> ChatHistoryResponse:
    transcript = await chat.transcript(project_id)
    return ChatHistoryResponse.from_transcript(transcript)
