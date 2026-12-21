"""The files API of Ilusia: stores and serves the product photos."""

import asyncio
import hmac
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pymongo import AsyncMongoClient
from pymongo.errors import PyMongoError
from starlette.exceptions import HTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import files, health
from app.core.config import Settings, get_settings
from app.core.infisical import InfisicalError, secrets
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


# The header with the key the Ilusia service sends, and the one route that needs no key: the
# container's health check, which tells nothing about the photos.
INTERNAL_KEY_HEADER = "X-Internal-Key"
OPEN_PATHS = {"/health"}


def is_internal(given: str | None, key: bytes | None) -> bool:
    """Whether the request carries the key, compared in constant time."""
    return bool(key and given) and hmac.compare_digest(given.encode(), key)


# After a cleanup that failed or waited for a save left halfway, the next one is this much later.
CLEANUP_RETRY_SECONDS = 600


async def clean_up_every(
    files: FileService,
    hours: float,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> None:
    """Deletes the photos no product uses now, and again every `hours`, until cancelled."""
    while True:
        wait = hours * 3600
        try:
            deleted = await files.clean_up()
        except PyMongoError as problem:
            logger.error("Could not delete the unused photos: %s", type(problem).__name__)
            wait = min(wait, CLEANUP_RETRY_SECONDS)
        else:
            if deleted is None:
                logger.info("A save is left halfway; the unused photos are deleted later.")
                wait = min(wait, CLEANUP_RETRY_SECONDS)
            elif deleted:
                logger.info("Deleted %d unused photos.", deleted)
        await sleep(wait)


@asynccontextmanager
async def cleaning(files: FileService, settings: Settings) -> AsyncIterator[None]:
    """Runs the cleanup of unused photos while the API runs, unless `cleanup_hours` is 0."""
    if settings.cleanup_hours <= 0:
        yield
        return
    task = asyncio.create_task(clean_up_every(files, settings.cleanup_hours))
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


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
            if settings.internal_api_key is None:
                raise InfisicalError("INTERNAL_API_KEY is missing.")
            app.state.internal_key = settings.internal_api_key.get_secret_value().encode()
            app.state.files = FileService(repository, settings.max_file_size)
            async with cleaning(app.state.files, settings):
                yield
            return
        try:
            found = await secrets(settings)
        except InfisicalError as problem:
            logger.error("Cannot start: %s", problem)
            await asyncio.sleep(settings.startup_retry_seconds)
            raise
        app.state.internal_key = found.internal_api_key.get_secret_value().encode()
        client: AsyncMongoClient = AsyncMongoClient(
            found.mongodb_uri, serverSelectionTimeoutMS=5000, appname="ilusia-files-api"
        )
        try:
            database = client.get_default_database()
            repository_in_use = MongoFileRepository(
                database[settings.files_collection],
                images=database[settings.images_collection],
                state=database[settings.state_collection],
            )
            app.state.files = FileService(repository_in_use, settings.max_file_size)
            logger.info("Ready; photos go to the %r collection.", settings.files_collection)
            async with cleaning(app.state.files, settings):
                yield
        finally:
            await client.close()

    app = FastAPI(
        title="Ilusia files API",
        version="1.1.1",
        lifespan=lifespan,
        docs_url="/docs" if settings.enable_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.enable_docs else None,
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)

    @app.middleware("http")
    async def internal_only(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Answers only the Ilusia service, which sends the key; the log never shows it."""
        if request.url.path not in OPEN_PATHS and not is_internal(
            request.headers.get(INTERNAL_KEY_HEADER),
            getattr(request.app.state, "internal_key", None),
        ):
            logger.warning("Refused a request without the internal key: %s", request.method)
            return error(403, "Only the Ilusia service may call this API.")
        return await call_next(request)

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
