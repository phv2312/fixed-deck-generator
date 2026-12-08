from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text


class Term(BaseModel):
    term: Text = Field(description="Term to define.")
    definition: Text = Field(description="Definition of the term.")


class GlossarySlide(BaseModel):
    type: Literal["glossary"] = Field(
        default="glossary", description="Slide type discriminator. The value is always 'glossary'."
    )
    title: str = Field(description="Slide headline.")
    terms: list[Term] = Field(min_length=1, max_length=12, description="Terms, between 1 and 12.")
