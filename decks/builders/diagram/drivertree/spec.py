from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text


class DriverNode(BaseModel):
    label: Text = Field(description="Node label.")
    value: Text | None = Field(default=None, description="Value shown at the node.")
    op: Literal["×", "+", "-", "x", "*"] | None = Field(
        default=None, description="Operator combining the children into this node."
    )
    children: list["DriverNode"] = Field(
        default=[], description=("Child nodes. The list is empty for a leaf.")
    )


class DriverTreeSlide(BaseModel):
    type: Literal["drivertree"] = Field(
        default="drivertree",
        description=("Slide type discriminator. The value is always 'drivertree'."),
    )
    title: str = Field(description="Slide headline.")
    root: DriverNode = Field(description="Root node of the driver tree.")
    highlight: Text | None = Field(default=None, description="Label of the node to emphasise.")
