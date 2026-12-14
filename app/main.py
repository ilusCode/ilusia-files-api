"""The files API of Ilusia: stores and serves the product photos."""

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pymongo import AsyncMongoClient
from pymongo.errors import PyMongoError
from starlette.exceptions import HTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import files, health
from app.core.config import Settings, get_settings
from app.core.infisical import InfisicalError, mongodb_uri
from app.repositories.files import FileRepository, MongoFileRepository
from app.services.files import (
    FileService,
    FileTooLargeError,
    InvalidFileError,
    MissingFileError,
)

logger = logging.getLogger("ilusia_files_api")

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}


def error(status_code: int, message: str) -> JSONResponse:
    """Errors look like those of the Node service: `{"error": "..."}`."""
    return JSONResponse(status_code=status_code, content={"error": message})


def create_app(
    settings: Settings | None = None, repository: FileRepository | None = None
) -> FastAPI:
    """With `repository`, it uses that one instead of connecting to MongoDB, as the tests do."""
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if repository is not None:
            app.state.files = FileService(repository, settings.max_file_size)
            yield
            return
        try:
            uri = await mongodb_uri(settings)
        except InfisicalError as problem:
            logger.error("Cannot start: %s", problem)
            await asyncio.sleep(settings.startup_retry_seconds)
            raise
        client: AsyncMongoClient = AsyncMongoClient(
            uri, serverSelectionTimeoutMS=5000, appname="ilusia-files-api"
        )
        try:
            collection = client.get_default_database()[settings.files_collection]
            app.state.files = FileService(MongoFileRepository(collection), settings.max_file_size)
            logger.info("Ready; photos go to the %r collection.", settings.files_collection)
            yield
        finally:
            await client.close()

    app = FastAPI(
        title="Ilusia files API",
        version="1.0.1",
        lifespan=lifespan,
        docs_url="/docs" if settings.enable_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.enable_docs else None,
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)

    @app.middleware("http")
    async def security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response

    @app.exception_handler(FileTooLargeError)
    async def too_large(_: Request, problem: FileTooLargeError) -> JSONResponse:
        return error(413, str(problem))

    @app.exception_handler(InvalidFileError)
    async def invalid(_: Request, problem: InvalidFileError) -> JSONResponse:
        return error(400, str(problem))

    @app.exception_handler(MissingFileError)
    async def not_found(_: Request, problem: MissingFileError) -> JSONResponse:
        return error(404, str(problem))

    @app.exception_handler(RequestValidationError)
    async def not_valid(_: Request, __: RequestValidationError) -> JSONResponse:
        return error(400, "The request is not valid.")

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, problem: HTTPException) -> JSONResponse:
        message = "Not found." if problem.status_code == 404 else str(problem.detail)
        return error(problem.status_code, message)

    @app.exception_handler(PyMongoError)
    async def database_error(_: Request, problem: PyMongoError) -> JSONResponse:
        logger.error("Database error: %s", type(problem).__name__)
        return error(503, "The database could not be used.")

    app.include_router(files.router)
    app.include_router(health.router)
    return app


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
# Its request lines carry the project's id; only its problems are of interest.
logging.getLogger("httpx").setLevel(logging.WARNING)
app = create_app()
