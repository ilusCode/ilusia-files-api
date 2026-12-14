from fastapi import Request

from app.services.files import FileService


def get_file_service(request: Request) -> FileService:
    """The service created when the API started."""
    return request.app.state.files
