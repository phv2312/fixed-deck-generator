from typing import Annotated, Self

from fastapi import Path
from pydantic import BaseModel, Field

from decks.api.payloads import PageQuery
from decks.builders.templates import SlideTemplate

TemplateId = Annotated[
    str,
    Path(
        pattern=r"^[a-z0-9_.-]{1,64}$",
        description="Template id, as the list gives it.",
        examples=["table"],
    ),
]


class TemplateQuery(PageQuery):
    """Query parameters of the template list."""

    family: str | None = Field(default=None, description="Only the templates of this family.")
    q: str | None = Field(
        default=None, max_length=100, description="Text to find in the id, title or description."
    )


class TemplateResponse(BaseModel):
    """One sample slide of the library."""

    id: str = Field(description="`<kind>` or `<kind>.<variant>`.", examples=["table"])
    kind: str = Field(description="Slide kind.", examples=["table"])
    family: str = Field(description="Family of the kind.", examples=["body"])
    title: str = Field(description="Name to show.", examples=["Table"])
    description: str = Field(
        description="When to use it.", examples=["Compare options across several attributes."]
    )

    @classmethod
    def from_template(cls, template: SlideTemplate) -> Self:
        """Build the response from a domain template."""
        return cls(
            id=template.id,
            kind=template.kind,
            family=template.family,
            title=template.title,
            description=template.description,
        )
