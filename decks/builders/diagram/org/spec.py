from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from decks.builders.diagram.exceptions import OrgNeedsMembersError
from decks.models.base import Text


class Person(BaseModel):
    name: Text = Field(description="Person's name.")
    role: Text | None = Field(default=None, description="Role or title.")


class OrgGroup(BaseModel):
    label: Text = Field(description="Group name.")
    members: list[Person] = Field(default=[], description="People in the group.")


class OrgSlide(BaseModel):
    type: Literal["org"] = Field(
        default="org", description="Slide type discriminator. The value is always 'org'."
    )
    title: str = Field(description="Slide headline.")
    head: Person = Field(description="Person at the top of the organisation.")
    members: list[Person] = Field(default=[], description="Direct reports of the head.")
    groups: list[OrgGroup] = Field(
        default=[], description="Grouped reports. The members or groups must not be empty."
    )

    @model_validator(mode="after")
    def _check(self) -> Self:
        if not self.members and not self.groups:
            raise OrgNeedsMembersError
        return self
