from dataclasses import dataclass
from http import HTTPStatus

from decks.exceptions import AppError


@dataclass(eq=False)
class RepositoryError(AppError):
    """Base class of repository errors."""


@dataclass(eq=False)
class ProjectNotFoundError(RepositoryError):
    """Raised when project … does not exist."""

    TEMPLATE = "project {project_id} does not exist"
    STATUS_CODE = HTTPStatus.NOT_FOUND
    project_id: str


@dataclass(eq=False)
class ArtifactCorruptError(RepositoryError):
    """Raised when artifact … is not valid JSON for its model."""

    TEMPLATE = "artifact {path} is not valid JSON for its model"
    path: str
