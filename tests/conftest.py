import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.repositories.files import StoredFile

# The first bytes of each type; enough for the API to recognize it.
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 24


class MemoryRepository:
    """Stands in for MongoDB in the tests."""

    def __init__(self) -> None:
        self.files: dict[str, StoredFile] = {}
        self.reachable = True
        # The `older_than` of each cleanup.
        self.cleanups: list = []

    async def insert(self, file_id: str, content_type: str, data: bytes) -> None:
        self.files[file_id] = StoredFile(content_type, data)

    async def find(self, file_id: str) -> StoredFile | None:
        return self.files.get(file_id)

    async def ping(self) -> None:
        if not self.reachable:
            from pymongo.errors import ServerSelectionTimeoutError

            raise ServerSelectionTimeoutError("no server")

    async def delete_unused(self, older_than) -> int:
        self.cleanups.append(older_than)
        return 0


def settings(**values) -> Settings:
    return Settings(_env_file=None, _secrets_dir=None, **values)


@pytest.fixture
def repository() -> MemoryRepository:
    return MemoryRepository()


@pytest.fixture
def client(repository):
    app = create_app(settings(max_file_size=1024), repository)
    with TestClient(app, base_url="http://127.0.0.1:4310") as test_client:
        yield test_client
