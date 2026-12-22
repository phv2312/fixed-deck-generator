from dataclasses import dataclass
from http import HTTPStatus

from decks.exceptions import AppError


@dataclass
class AgentsError(AppError):
    TEMPLATE = "agent layer error"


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
class DeckJobsMissingError(DeckError):
    TEMPLATE = "this context cannot start a generation"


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
class SlideNotWrittenError(DeckError):
    TEMPLATE = "the writer made no slide {slide_id}: {reason}"
    slide_id: str
    reason: str


@dataclass
class SlideReportedError(DeckError):
    TEMPLATE = "the writer made no slide {slide_id}: {reason}"
    slide_id: str
    reason: str
    status: str
    slide_ids: list[str]


@dataclass
class NoRunningWriterError(DeckError):
    TEMPLATE = "no writer runs, so there is nothing to steer; use spawn_writer"


@dataclass
class DeckBeingWrittenError(DeckError):
    TEMPLATE = "writers already write every slide; pass the words of the user on with steer"
    STATUS_CODE = HTTPStatus.CONFLICT


@dataclass
class RunCancelledError(DeckError):
    TEMPLATE = "the user stopped the writers; start them only when the user asks"
    STATUS_CODE = HTTPStatus.CONFLICT


@dataclass
class UnaskedRedrawError(DeckError):
    TEMPLATE = "the deck exists; draw every slide again only when the user asks"
    STATUS_CODE = HTTPStatus.CONFLICT


@dataclass
class NoUserMessageError(DeckError):
    TEMPLATE = "this turn has no message of the user to pass on"


@dataclass
class ElementEditFailedError(DeckError):
    TEMPLATE = "the AI could not change the element: {reason}"
    STATUS_CODE = HTTPStatus.UNPROCESSABLE_ENTITY
    reason: str


@dataclass
class CallFailedError(AgentsError):
    TEMPLATE = "the call gave no answer: {reason}"
    reason: str


@dataclass
class FetchError(AgentsError):
    TEMPLATE = "cannot fetch the page: {reason}"
    reason: str
