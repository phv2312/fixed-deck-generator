from dataclasses import dataclass
from http import HTTPStatus

from decks.exceptions import AppError


@dataclass(eq=False)
class RepositoryError(AppError):
    pass


@dataclass(eq=False)
class ProjectNotFoundError(RepositoryError):
    TEMPLATE = "project {project_id} does not exist"
    STATUS_CODE = HTTPStatus.NOT_FOUND
    project_id: str


@dataclass(eq=False)
class ArtifactCorruptError(RepositoryError):
    TEMPLATE = "artifact {path} is not valid JSON for its model"
    path: str


@dataclass(eq=False)
class DeckMissingError(RepositoryError):
    TEMPLATE = "the project has no deck yet"
    STATUS_CODE = HTTPStatus.NOT_FOUND


@dataclass(eq=False)
class SlideNotFoundError(RepositoryError):
    TEMPLATE = "slide {slide_id} does not exist"
    STATUS_CODE = HTTPStatus.NOT_FOUND
    slide_id: str


@dataclass(eq=False)
class AssetPathError(RepositoryError):
    TEMPLATE = "{path} is not an asset path; use a path of an uploaded picture"
    path: str


@dataclass(eq=False)
class AssetMissingError(RepositoryError):
    TEMPLATE = "asset {path} does not exist"
    STATUS_CODE = HTTPStatus.NOT_FOUND
    path: str


@dataclass(eq=False)
class TokenBudgetExceededError(RepositoryError):
    TEMPLATE = "project {project_id} used {used} of its {budget} tokens"
    STATUS_CODE = HTTPStatus.CONFLICT
    project_id: str
    used: int
    budget: int


@dataclass(eq=False)
class KnowledgeNotFoundError(RepositoryError):
    TEMPLATE = "knowledge entry {entry_id} does not exist"
    STATUS_CODE = HTTPStatus.NOT_FOUND
    entry_id: str


@dataclass(eq=False)
class KnowledgeLimitError(RepositoryError):
    TEMPLATE = "the project already has {limit} knowledge entries"
    STATUS_CODE = HTTPStatus.CONFLICT
    limit: int
