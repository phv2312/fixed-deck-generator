from http import HTTPStatus

from fastapi import APIRouter, Response, UploadFile

from decks.api.deps import ProjectLock
from decks.api.payloads import PageResponse
from decks.api.projects.payloads import ProjectId
from decks.api.uploads.deps import UploadServiceDep
from decks.api.uploads.openapi.descriptions import UploadDocs
from decks.api.uploads.openapi.responses import UploadResponses
from decks.api.uploads.payloads import UploadId, UploadResponse

router = APIRouter()

CONTENT_HEADERS = {
    "Content-Security-Policy": "sandbox; default-src 'none'",
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "private, max-age=3600",
}


@router.post(
    "/{project_id}/uploads",
    summary=UploadDocs.CREATE.summary,
    description=UploadDocs.CREATE.description,
    status_code=HTTPStatus.CREATED,
    response_model=UploadResponse,
    responses=UploadResponses.CREATE,
    dependencies=[ProjectLock],
)
async def create_upload(
    project_id: ProjectId, file: UploadFile, uploads: UploadServiceDep
) -> UploadResponse:
    data = await file.read(uploads.max_bytes + 1)
    manifest = await uploads.add(project_id, file.filename or "", data)
    return UploadResponse.from_manifest(manifest, project_id=project_id)


@router.get(
    "/{project_id}/uploads",
    summary=UploadDocs.LIST.summary,
    description=UploadDocs.LIST.description,
    response_model=PageResponse[UploadResponse],
    responses=UploadResponses.LIST,
)
async def list_uploads(
    project_id: ProjectId, uploads: UploadServiceDep
) -> PageResponse[UploadResponse]:
    manifests = await uploads.pictures(project_id)
    items = [UploadResponse.from_manifest(m, project_id=project_id) for m in manifests]
    return PageResponse(items=items, total=len(items))


@router.get(
    "/{project_id}/uploads/{upload_id}/content",
    summary=UploadDocs.CONTENT.summary,
    description=UploadDocs.CONTENT.description,
    response_class=Response,
    responses=UploadResponses.CONTENT,
)
async def read_upload_content(
    project_id: ProjectId, upload_id: UploadId, uploads: UploadServiceDep
) -> Response:
    picture = await uploads.content(project_id, upload_id)
    return Response(picture.data, media_type=picture.mime, headers=CONTENT_HEADERS)
