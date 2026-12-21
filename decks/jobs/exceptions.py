from dataclasses import dataclass
from http import HTTPStatus

from decks.exceptions import AppError


@dataclass
class TaskCycleError(AppError):
    TEMPLATE = "slide {slide_id} cannot wait for {blocker_id}: they would wait for each other"
    STATUS_CODE = HTTPStatus.CONFLICT
    slide_id: str
    blocker_id: str


@dataclass
class QuestionNotFoundError(AppError):
    TEMPLATE = "question {question_id} does not exist"
    STATUS_CODE = HTTPStatus.NOT_FOUND
    question_id: str
