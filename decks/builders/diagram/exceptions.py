from dataclasses import dataclass

from decks.models.exceptions import ModelError


@dataclass
class OrgNeedsMembersError(ModelError):
    TEMPLATE = "org: needs members or groups"


@dataclass
class PyramidRingLevelsError(ModelError):
    TEMPLATE = "pyramid: style rings needs between 3 and 5 levels, got {count}"
    count: int


@dataclass
class SwimlaneUnknownLaneError(ModelError):
    TEMPLATE = "swimlanes: step '{step}' uses unknown lane '{lane}'"
    step: str
    lane: str


@dataclass
class SwimlaneLinkOutOfRangeError(ModelError):
    TEMPLATE = "swimlanes: link {source}->{target} outside steps 0..{last}"
    source: int
    target: int
    last: int
