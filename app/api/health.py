from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.dependencies import get_file_service
from app.api.schemas import ErrorMessage, Health
from app.services.files import FileService

router = APIRouter(tags=["health"])


@router.get("/health", responses={503: {"model": ErrorMessage}})
async def health(service: Annotated[FileService, Depends(get_file_service)]) -> Health:
    """Whether the API can reach the database; the container's health check calls it."""
    await service.check()
    return Health(status="ok")
