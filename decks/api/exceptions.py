from dataclasses import dataclass

from decks.exceptions import AppError


@dataclass(eq=False)
class ContainerNotStartedError(AppError):
    TEMPLATE = "the app container is not started"
