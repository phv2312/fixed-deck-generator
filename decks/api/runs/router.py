from fastapi import APIRouter

from decks.api.deps import ProjectLock
from decks.api.programs.deps import ProgramsDep
from decks.api.projects.payloads import ProjectId
from decks.api.runs.deps import DeckJobsDep, OrchestratorDep
from decks.api.runs.openapi.descriptions import RunDocs
from decks.api.runs.openapi.responses import RunResponses
from decks.api.runs.payloads import AnswerCreate, QuestionsResponse, RunResponse

router = APIRouter()


@router.get(
    "/{project_id}/run",
    summary=RunDocs.READ.summary,
    description=RunDocs.READ.description,
    response_model=RunResponse | None,
    responses=RunResponses.READ,
)
async def read_run(
    project_id: ProjectId, jobs: DeckJobsDep, orchestrator: OrchestratorDep
) -> RunResponse | None:
    run = await jobs.latest(project_id)
    return RunResponse.from_run(run, orchestrating=orchestrator.busy(project_id))


@router.post(
    "/{project_id}/run/cancel",
    summary=RunDocs.CANCEL.summary,
    description=RunDocs.CANCEL.description,
    response_model=RunResponse | None,
    responses=RunResponses.READ,
)
async def cancel_run(project_id: ProjectId, jobs: DeckJobsDep) -> RunResponse | None:
    return RunResponse.from_run(await jobs.cancel(project_id))


@router.post(
    "/{project_id}/run/retry",
    summary=RunDocs.RETRY.summary,
    description=RunDocs.RETRY.description,
    response_model=RunResponse | None,
    responses=RunResponses.RETRY,
    dependencies=[ProjectLock],
)
async def retry_run(project_id: ProjectId, jobs: DeckJobsDep) -> RunResponse | None:
    return RunResponse.from_run(await jobs.retry(project_id))


@router.get(
    "/{project_id}/questions",
    summary=RunDocs.QUESTIONS.summary,
    description=RunDocs.QUESTIONS.description,
    response_model=QuestionsResponse,
    responses=RunResponses.QUESTIONS,
)
async def read_questions(project_id: ProjectId, jobs: DeckJobsDep) -> QuestionsResponse:
    return QuestionsResponse.from_questions(await jobs.questions(project_id))


@router.post(
    "/{project_id}/questions/{question_id}/answer",
    summary=RunDocs.ANSWER.summary,
    description=RunDocs.ANSWER.description,
    response_model=QuestionsResponse,
    responses=RunResponses.ANSWER,
    dependencies=[ProjectLock],
)
async def answer_question(
    project_id: ProjectId,
    question_id: str,
    body: AnswerCreate,
    jobs: DeckJobsDep,
    programs: ProgramsDep,
) -> QuestionsResponse:
    await jobs.answer(project_id, question_id, body.answer)
    await programs.answered(project_id)
    return QuestionsResponse.from_questions(await jobs.questions(project_id))
