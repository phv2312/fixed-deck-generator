from typing import Literal

from pydantic import AliasChoices, BaseModel, Field

from decks.builders.layout.shared import Lines, Txt


class AgendaItem(BaseModel):
    text: Txt = Field(
        validation_alias=AliasChoices("text", "topic"), description="Agenda entry text."
    )
    icon: Txt | None = Field(default=None, description="Optional icon name.")
    time: Txt | None = Field(
        default=None,
        description="Optional time slot. Any item with a time or owner makes a timed agenda table.",
    )
    owner: Txt | None = Field(default=None, description="Optional owner or speaker.")


class AgendaSlide(BaseModel):
    type: Literal["agenda"] = Field(
        default="agenda", description="Slide type discriminator. The value is always 'agenda'."
    )
    title: Txt = Field(default="Agenda", description="Slide title.")
    lead: Lines | None = Field(
        default=None, description="Optional lead-in text. Use a string or a list of lines."
    )
    current: int | None = Field(
        default=None,
        description=("0-based index of the current entry. A plain agenda dims the others."),
    )
    items: list[AgendaItem] = Field(
        min_length=1, max_length=10, description="Agenda entries, between 1 and 10."
    )
