from decks.api.chat.models import ChatTranscript
from tests.api.chat.conftest import QUESTION_ARGS, assistant, call, output


def user(text: str) -> dict[str, object]:
    return {"role": "user", "content": text}


def test_groups_items_into_messages() -> None:
    transcript = ChatTranscript(
        [
            user("hi"),
            {"type": "reasoning", "id": "r1", "summary": []},
            call("c1", "set_meta", {"key": "audience"}),
            output("c1", "ok"),
            assistant("Done."),
            user("thanks"),
        ]
    )
    messages = transcript.messages
    assert [(m.id, m.role, m.text) for m in messages] == [
        ("m0", "user", "hi"),
        ("m2", "assistant", "Done."),
        ("m5", "user", "thanks"),
    ]
    assert [c.name for c in messages[1].tool_calls] == ["set_meta"]


def test_tool_call_has_name_and_status() -> None:
    transcript = ChatTranscript(
        [user("go"), call("c1", "make_picture", {"n": 1}), output("c1", "ok")]
    )
    (tool,) = transcript.messages[1].tool_calls
    assert (tool.name, tool.status, tool.duration_ms) == ("make_picture", "done", None)


def test_call_without_output_is_running_or_error() -> None:
    items = [user("go"), call("c1", "slow", {})]
    assert ChatTranscript(items, running=True).messages[1].tool_calls[0].status == "running"
    assert ChatTranscript(items, running=False).messages[1].tool_calls[0].status == "error"


def test_question_is_pending_until_the_user_answers() -> None:
    asked = [user("go"), call("c1", "ask_user_question", QUESTION_ARGS), output("c1", "question=")]
    transcript = ChatTranscript(asked)
    question = transcript.messages[1].question
    assert question is not None
    assert question.options == ["Students", "ML engineers"]
    assert transcript.pending_question == question
    assert ChatTranscript([*asked, user("Students")]).pending_question is None


def test_bad_arguments_do_not_break_the_transcript() -> None:
    broken = {"type": "function_call", "call_id": "c1", "name": "x", "arguments": "{oops"}
    (tool,) = ChatTranscript([user("go"), broken]).messages[1].tool_calls
    assert tool.name == "x"
