from typing import Annotated

from fastapi import Path
from pydantic import BaseModel, ConfigDict, Field

from decks import limits
from decks.agents.models import Question

ProjectId = Annotated[
    str,
    Path(
        pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$",
        description="Project id.",
        examples=["4f1c9a2e7b3d4c5e8a6b0d1e2f3a4b5c"],
    ),
]


class PageQuery(BaseModel):
    """Query parameters of each list endpoint."""

    model_config = ConfigDict(extra="forbid")

    limit: int = Field(
        default=50, ge=1, le=limits.PAGE_SIZE.value, description="How many items to return at most."
    )
    offset: int = Field(default=0, ge=0, description="How many items to skip.")


class PageResponse[T](BaseModel):
    """Response body of a list endpoint."""

    items: list[T] = Field(description="The items of this page.")
    total: int = Field(description="How many items exist in all pages.")


class QuestionResponse(BaseModel):
    """A question that the agent asks the user. The user answers it with the next chat message."""

    question: str = Field(description="The question text.")
    options: list[str] | None = Field(
        description="Answers to pick from, or null for a free-text question."
    )
    allow_multiple: bool = Field(description="Whether the user may pick more than one option.")
    free_text: bool = Field(description="Whether the user may type an answer of their own.")

    @classmethod
    def from_question(cls, question: Question) -> "QuestionResponse":
        return cls(
            question=question.question,
            options=question.options,
            allow_multiple=question.allow_multiple,
            free_text=question.free_text,
        )
