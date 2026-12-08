from dataclasses import dataclass

from decks.models.exceptions import ModelError


@dataclass
class EvaluationCriteriaMismatchError(ModelError):
    TEMPLATE = "evaluation: scores needs one row per criterion, got {rows} rows for {criteria}"
    rows: int
    criteria: int


@dataclass
class EvaluationOptionMismatchError(ModelError):
    TEMPLATE = "evaluation: every scores row needs one cell per option, expected {options}"
    options: int


@dataclass
class RaciAssignmentCountError(ModelError):
    TEMPLATE = "raci: '{activity}' needs {roles} assignments"
    activity: str
    roles: int


@dataclass
class RaciInvalidAssignmentError(ModelError):
    TEMPLATE = "raci: '{activity}' has an assignment outside R/A/C/I"
    activity: str


@dataclass
class RaciAccountableCountError(ModelError):
    TEMPLATE = "raci: '{activity}' needs exactly one A"
    activity: str
