from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from decks.builders.layout.exceptions import ContactTooManyPeopleError
from decks.builders.layout.shared import Txt


class Person(BaseModel):
    name: Txt = Field(description="Person's name.")
    role: Txt | None = Field(default=None, description="Role or title.")
    mail: Txt | None = Field(default=None, description="Email address.")
    phone: Txt | None = Field(default=None, description="Phone number.")
    text: Txt | None = Field(default=None, description="Short bio or note. Makes a team grid.")
    photo: Txt | None = Field(
        default=None, description="Optional image file path or URL. Makes a team grid."
    )


class ContactSlide(BaseModel):
    type: Literal["contact"] = Field(
        default="contact", description="Slide type discriminator. The value is always 'contact'."
    )
    title: Txt = Field(default="Contact", description="Slide title.")
    people: list[Person] = Field(
        min_length=1,
        max_length=8,
        description=(
            "People, between 1 and 8. Contact cards take up to 6. Any person with a photo or a "
            "text makes a team grid instead."
        ),
    )

    @model_validator(mode="after")
    def _check(self) -> Self:
        if len(self.people) > 6 and not any(p.photo or p.text for p in self.people):
            raise ContactTooManyPeopleError(len(self.people))
        return self
