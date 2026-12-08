from dataclasses import dataclass

from decks.exceptions import AppError


@dataclass(eq=False)
class ProjectsApiError(AppError):
    pass
