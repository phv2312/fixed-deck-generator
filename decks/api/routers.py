from fastapi import APIRouter

from decks.api.chat import router as chat
from decks.api.deck import router as deck
from decks.api.memory import router as memory
from decks.api.plan import router as plan
from decks.api.programs import router as programs
from decks.api.projects import router as projects
from decks.api.publish import router as publish
from decks.api.runs import router as runs
from decks.api.uploads import router as uploads
from decks.api.usage import router as usage


def create_api_router() -> APIRouter:
    router = APIRouter(prefix="/api")
    router.include_router(create_v1_router(), prefix="/v1")
    return router


def create_v1_router() -> APIRouter:
    router = APIRouter()
    router.include_router(projects.router, prefix="/projects", tags=["Projects"])
    router.include_router(chat.router, prefix="/projects", tags=["Chat"])
    router.include_router(deck.router, prefix="/projects", tags=["Deck"])
    router.include_router(memory.router, prefix="/projects", tags=["Memory"])
    router.include_router(plan.router, prefix="/projects", tags=["Plan"])
    router.include_router(programs.router, prefix="/projects", tags=["Programs"])
    router.include_router(publish.router, prefix="/projects", tags=["Publish"])
    router.include_router(runs.router, prefix="/projects", tags=["Runs"])
    router.include_router(uploads.router, prefix="/projects", tags=["Uploads"])
    router.include_router(usage.router, prefix="/projects", tags=["Usage"])
    return router
