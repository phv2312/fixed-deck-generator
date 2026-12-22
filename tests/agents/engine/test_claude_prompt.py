from agents.items import TResponseInputItem

from decks.agents.engine.claude_prompt import RECORD_FOOTER, RECORD_HEADER, ClaudePrompt

PIXEL = "data:image/png;base64,QUJD"


def texts(prompt: ClaudePrompt) -> list[str]:
    return [block.get("text", block["type"]) for block in prompt.content]


def test_one_message_goes_as_it_is() -> None:
    assert texts(ClaudePrompt.of("Make a deck")) == ["Make a deck"]


def test_a_picture_becomes_a_claude_image_block() -> None:
    item: TResponseInputItem = {
        "role": "user",
        "content": [{"type": "input_image", "image_url": PIXEL, "detail": "auto"}],
    }
    source = {"type": "base64", "media_type": "image/png", "data": "QUJD"}
    assert ClaudePrompt.of([item]).content == [{"type": "image", "source": source}]


def test_the_history_is_a_record_before_the_new_input() -> None:
    history: list[TResponseInputItem] = [
        {"role": "user", "content": "Draft it"},
        {"type": "function_call", "call_id": "c1", "name": "set_meta", "arguments": "{}"},
        {"type": "function_call_output", "call_id": "c1", "output": "ok"},
        {"type": "reasoning", "id": "r1", "summary": []},
        {
            "type": "message",
            "id": "m1",
            "role": "assistant",
            "status": "completed",
            "content": [{"type": "output_text", "text": "Done", "annotations": []}],
        },
    ]
    said = texts(ClaudePrompt.of([{"role": "user", "content": "Again"}], history=history))
    assert said[0] == RECORD_HEADER
    assert said[1:4] == ["<user>", "Draft it", "</user>"]
    assert said[4:6] == [
        '<tool_call name="set_meta">{}</tool_call>',
        "<tool_result>ok</tool_result>",
    ]
    assert said[6:9] == ["<assistant>", "Done", "</assistant>"]
    assert said[9:] == [RECORD_FOOTER, "<user>", "Again", "</user>"]


def test_without_a_history_the_last_item_is_the_new_input() -> None:
    items: list[TResponseInputItem] = [
        {"role": "user", "content": "Write it"},
        {"role": "assistant", "content": "<section/>"},
        {"role": "user", "content": "Fix it"},
    ]
    said = texts(ClaudePrompt.of(items))
    assert said[said.index(RECORD_FOOTER) + 1 :] == ["<user>", "Fix it", "</user>"]
