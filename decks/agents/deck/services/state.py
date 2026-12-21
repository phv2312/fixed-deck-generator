from collections.abc import Iterable, Mapping, Sequence
from typing import cast

from agents.items import TResponseInputItem

from decks.agents.history import HistoryTrimmer

FULL_HEADER = "[deck state]"
CHANGES_HEADER = "[deck state changes]"
REPORTS_HEADER = "[reports]"


class DeckState:
    """The state of the deck as the deck agent reads it: all of it once, then only the changes.

    What the model has seen is read back from the history that it gets. When the full state left
    that history (a new or a cut session), it is sent again.
    """

    def __init__(self, history: Sequence[TResponseInputItem]) -> None:
        self._full = False
        self._seen: dict[str, str] = {}
        for item in HistoryTrimmer().trim(list(history)):
            raw = cast(dict[str, object], item)
            content = raw.get("content")
            if raw.get("role") != "developer" or not isinstance(content, str):
                continue
            header, *lines = content.split(f"\n{REPORTS_HEADER}", 1)[0].splitlines()
            self._full |= header == FULL_HEADER
            self._seen |= {line.split(":", 1)[0]: line for line in lines}

    def note(self, state: Mapping[str, str], reports: Iterable[str]) -> str | None:
        """The developer message for this turn, or ``None`` when there is nothing new.

        ``state`` maps a key, such as a slide id, to its value.
        """
        lines = {key: f"{key}: {value}" for key, value in state.items()}
        if self._full:
            changed = [line for key, line in lines.items() if self._seen.get(key) != line]
            changed += [f"{key}: removed" for key in self._seen if key not in lines]
            parts = [CHANGES_HEADER, *changed] if changed else []
        else:
            parts = [FULL_HEADER, *lines.values()]
        if reports := list(reports):
            parts += [REPORTS_HEADER, *reports]
        return "\n".join(parts) if parts else None
