from dataclasses import dataclass

from decks.models.exceptions import ModelError


@dataclass
class ContactTooManyPeopleError(ModelError):
    TEMPLATE = "contact: cards take at most 6 people, got {count}; add a text for a team grid"
    count: int
