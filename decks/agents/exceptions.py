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
class PlanMissingError(PlanError):
    TEMPLATE = "the project has no plan yet"
    STATUS_CODE = HTTPStatus.CONFLICT


@dataclass
class PlanIncompleteError(PlanError):
    TEMPLATE = "the plan is incomplete, missing: {missing}"
    STATUS_CODE = HTTPStatus.CONFLICT
    missing: list[str]


@dataclass
class PlanNotApprovedError(PlanError):
    TEMPLATE = "the plan is not approved"


@dataclass
class SlideNotFoundError(PlanError):
    TEMPLATE = "slide {slide_id} does not exist"
    STATUS_CODE = HTTPStatus.NOT_FOUND
    slide_id: str


@dataclass
class ElementNotFoundError(PlanError):
    TEMPLATE = "element {element_id} does not exist in slide {slide_id}"
    slide_id: str
    element_id: str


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
class RepairBudgetExceededError(DeckError):
    TEMPLATE = "no repair attempts remain for project {project_id}"
    project_id: str


@dataclass
class TurnInProgressError(DeckError):
    TEMPLATE = "a chat turn is already running for project {project_id}"
    STATUS_CODE = HTTPStatus.CONFLICT
    project_id: str


@dataclass
class UnsupportedKindError(DeckError):
    TEMPLATE = "slide kind {kind} is not registered"
    kind: str


@dataclass
class FillFailedError(DeckError):
    TEMPLATE = "could not fill slide {slide_id} of kind {kind}: {reason}"
    kind: str
    slide_id: str
    reason: str


@dataclass
class StyleNotSupportedError(DeckError):
    TEMPLATE = "element {element_id} of type {element_type} does not support {field}"
    element_id: str
    element_type: str
    field: str


@dataclass
class FieldNotEditableError(DeckError):
    TEMPLATE = "an edit of element {element_id} may not change {field}"
    STATUS_CODE = HTTPStatus.UNPROCESSABLE_ENTITY
    element_id: str
    field: str


@dataclass
class ChartSeriesCountError(DeckError):
    TEMPLATE = (
        "a doughnut chart shows one series, got {count}: keep one, and say which in your reply"
    )
    STATUS_CODE = HTTPStatus.UNPROCESSABLE_ENTITY
    count: int


@dataclass
class ElementNotEditableError(DeckError):
    TEMPLATE = "element {element_id} of type {element_type} cannot be edited with AI: {reason}"
    STATUS_CODE = HTTPStatus.UNPROCESSABLE_ENTITY
    element_id: str
    element_type: str
    reason: str


@dataclass
class ElementEditFailedError(DeckError):
    TEMPLATE = "the AI could not change element {element_id}: {reason}"
    STATUS_CODE = HTTPStatus.UNPROCESSABLE_ENTITY
    element_id: str
    reason: str


@dataclass
class InvalidSlideCountError(PlanError):
    TEMPLATE = "slide_count {value} is not a positive whole number, such as 8"
    value: str


@dataclass
class InvalidThemeError(PlanError):
    TEMPLATE = "theme {theme} is not available, use one of: {allowed}"
    theme: str
    allowed: list[str]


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
class PictureNotFoundError(PlanError):
    TEMPLATE = "{path} is not a picture of this project; use a path from the picture lists"
    path: str


@dataclass
class KindCannotShowPictureError(PlanError):
    TEMPLATE = "slide kind {kind} cannot show a picture; pass kind as one of: {allowed}"
    kind: str
    allowed: str
