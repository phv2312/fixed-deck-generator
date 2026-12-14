from typing import ClassVar, Final

from decks.api.chat.payloads import (
    ChatHistoryResponse,
    ChatMessageResponse,
    ToolCallResponse,
)
from decks.api.payloads import QuestionResponse

QUESTION: Final = QuestionResponse(
    question="Who is the deck for?",
    options=["Students", "ML engineers", "Nontechnical stakeholders"],
    allow_multiple=False,
    free_text=True,
)


class ChatExamples:
    HISTORY: ClassVar[ChatHistoryResponse] = ChatHistoryResponse(
        messages=[
            ChatMessageResponse(
                id="m0",
                role="user",
                text="Make a deck for the autumn launch.",
                tool_calls=[],
                question=None,
            ),
            ChatMessageResponse(
                id="m1",
                role="assistant",
                text="",
                tool_calls=[
                    ToolCallResponse(
                        id="call_1",
                        name="ask_user_question",
                        status="done",
                        duration_ms=None,
                    )
                ],
                question=QUESTION,
            ),
        ],
        running=False,
        pending_question=QUESTION,
    )
    STREAM: ClassVar[str] = (
        'event: run_started\ndata: {"type":"run_started","agent":"interview","phase":"draft"}\n\n'
        'event: tool_started\ndata: {"type":"tool_started","name":"set_meta"}\n\n'
        'event: token\ndata: {"type":"token","text":"The plan is ready."}\n\n'
        'event: usage\ndata: {"type":"usage","budget":512000,"input":8200,"cached_input":3100,'
        '"output":640,"total":8840,"remaining":503160,"percent":1.7}\n\n'
        'event: done\ndata: {"type":"done"}\n\n'
    )
