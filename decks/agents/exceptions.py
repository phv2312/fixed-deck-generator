from dataclasses import dataclass
from http import HTTPStatus

from decks.exceptions import AppError
from decks.models.usage import TokenUsage


@dataclass
class AgentsError(AppError):
    TEMPLATE = "agent layer error"


@dataclass
class ModelRunError(AgentsError):
    """A run of an agent failed. ``usage`` is what it used before that."""

    TEMPLATE = "{kind}: {detail}"
    kind: str
    detail: str
    usage: TokenUsage


@dataclass
class ModelUnavailableError(AgentsError):
    """The model service failed for now: a limit, an overload or a lost connection."""

    TEMPLATE = "the model is not available: {detail}"
    STATUS_CODE = HTTPStatus.SERVICE_UNAVAILABLE
    detail: str


@dataclass
class PlanError(AgentsError):
    pass


@dataclass
class PlanIncompleteError(PlanError):
    TEMPLATE = "the plan is incomplete, missing: {missing}"
    STATUS_CODE = HTTPStatus.CONFLICT
    missing: list[str]


@dataclass
class PlanNotApprovedError(PlanError):
    TEMPLATE = "the plan is not approved"


@dataclass
class DeckError(AgentsError):
    pass


@dataclass
class DeckNotReadyError(DeckError):
    TEMPLATE = "the deck is not generated yet, the project is in phase {phase}"
    STATUS_CODE = HTTPStatus.CONFLICT
    phase: str


@dataclass
class LastSlideError(DeckError):
    TEMPLATE = "slide {slide_id} is the only slide of the deck"
    STATUS_CODE = HTTPStatus.CONFLICT
    slide_id: str


@dataclass
class TurnInProgressError(DeckError):
    TEMPLATE = "a chat turn is already running for project {project_id}"
    STATUS_CODE = HTTPStatus.CONFLICT
    project_id: str


@dataclass
class MetaLengthMismatchError(PlanError):
    TEMPLATE = "set_meta got {keys} keys and {values} values; pass lists of equal length"
    keys: int
    values: int


@dataclass
class PlanMetaMissingError(PlanError):
    TEMPLATE = "set these meta keys before you add slides: {missing}"
    missing: list[str]


@dataclass
class NoSlidesError(PlanError):
    TEMPLATE = "the plan has no slides; call add_plan_slides first"


@dataclass
class ElementEditFailedError(DeckError):
    TEMPLATE = "the AI could not change the element: {reason}"
    STATUS_CODE = HTTPStatus.UNPROCESSABLE_ENTITY
    reason: str
