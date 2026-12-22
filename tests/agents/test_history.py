import pytest

from decks.models.chat import ChatHistory, Item


def _user(text: str) -> Item:
    return {"role": "user", "content": text}


def _call(call_id: str) -> Item:
    return {"type": "function_call", "call_id": call_id, "name": "t", "arguments": "{}"}


def _output(call_id: str, text: str) -> Item:
    return {"type": "function_call_output", "call_id": call_id, "output": text}


def _outputs(items: list[Item]) -> list[str]:
    return [i["output"] for i in items if "output" in i]


def test_drops_items_before_the_first_user_message() -> None:
    items = [_output("c0", "orphan"), _user("hi"), _call("c1"), _output("c1", "ok")]
    assert ChatHistory(items).trimmed() == items[1:]


def test_keeps_items_when_there_is_no_user_message() -> None:
    items = [_call("c1"), _output("c1", "ok")]
    assert ChatHistory(items).trimmed() == items


@pytest.mark.parametrize(
    ("turn", "expected_shortened"),
    [
        ("old", True),
        ("current", False),
    ],
)
def test_shortens_only_outputs_of_earlier_turns(turn: str, expected_shortened: bool) -> None:
    big = "x" * 50
    items = [_user("a"), _call("c1"), _output("c1", big), _user("b")]
    if turn == "current":
        items = [_user("a"), _user("b"), _call("c1"), _output("c1", big)]
    result = _outputs(ChatHistory(items).trimmed(max_output_chars=10))
    assert result == (["x" * 10 + ChatHistory.ELIDED_NOTE] if expected_shortened else [big])


def test_short_outputs_are_unchanged() -> None:
    items = [_user("a"), _call("c1"), _output("c1", "short"), _user("b")]
    assert ChatHistory(items).trimmed(max_output_chars=10) == items
