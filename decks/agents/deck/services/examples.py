from pathlib import Path

from decks.agents.deck.models import FewShot

FEWSHOT_DIR = Path(__file__).parent.parent / "fewshot"


class FewShotLibrary:
    """Load ``fewshot/``: an example is ``<name>.json`` (input) and ``<name>.html`` (output)."""

    ORDER = ("cover", "ring", "lanes", "code", "cards", "tradeoff")

    def __init__(self, directory: Path = FEWSHOT_DIR) -> None:
        self._directory = directory

    def load(self) -> list[FewShot]:
        return [
            FewShot(
                name=name,
                input=(self._directory / f"{name}.json").read_text(encoding="utf-8").strip(),
                html=(self._directory / f"{name}.html").read_text(encoding="utf-8").strip(),
            )
            for name in self.ORDER
        ]
