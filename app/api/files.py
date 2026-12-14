"""`/api/files`: the same routes the Ilusia app has always called."""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request, Response, status

from app.api.dependencies import get_file_service
from app.api.schemas import ErrorMessage, FileCreated
from app.services.files import FileService, FileTooLargeError

router = APIRouter(prefix="/api/files", tags=["files"])

NOT_FOUND = {"model": ErrorMessage, "description": "There is no photo with that id."}


async def read_body(request: Request, limit: int) -> bytes:
    """The body of the request, stopping as soon as it goes over the limit."""
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > limit:
        raise FileTooLargeError("The content is too large.")
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > limit:
            raise FileTooLargeError("The content is too large.")
    return bytes(body)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"model": ErrorMessage, "description": "Not an accepted image."},
        413: {"model": ErrorMessage, "description": "Larger than the limit."},
    },
)
async def upload(
    request: Request,
    service: Annotated[FileService, Depends(get_file_service)],
    content_type: Annotated[str, Header()] = "",
) -> FileCreated:
    """Saves a photo sent as the raw body, with its type in `Content-Type`."""
    media_type = content_type.split(";")[0].strip().lower()
    data = await read_body(request, service.max_size)
    return FileCreated(id=await service.save(media_type, data))


@router.get(
    "/{file_id}",
    response_class=Response,
    responses={200: {"content": {"image/*": {}}}, 404: NOT_FOUND},
)
async def download(
    file_id: str, service: Annotated[FileService, Depends(get_file_service)]
) -> Response:
    """Returns a photo. Its content never changes, so browsers may keep it."""
    file = await service.get(file_id)
    return Response(
        content=file.data,
        media_type=file.content_type,
        headers={"Cache-Control": "private, max-age=31536000, immutable"},
    )
