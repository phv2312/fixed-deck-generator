from dataclasses import dataclass

from decks.models.exceptions import ModelError


@dataclass
class MekkoColumnLengthError(ModelError):
    TEMPLATE = "mekko: column '{column}' needs {expected} values"
    column: str
    expected: int
