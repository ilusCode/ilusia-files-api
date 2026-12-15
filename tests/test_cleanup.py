import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from pymongo.errors import ServerSelectionTimeoutError

from app.main import CLEANUP_RETRY_SECONDS, clean_up_every, create_app
from app.repositories.files import MongoFileRepository
from app.services.files import FileService
from tests.conftest import MemoryRepository, settings


class FakeCollection:
    """The few operations the cleanup uses, recording what it is asked."""

    def __init__(self, documents: list[dict] | None = None) -> None:
        self.documents = documents or []
        self.deleted: list[dict] = []

    async def find_one(self, query: dict, projection: dict | None = None) -> dict | None:
        return next((d for d in self.documents if d["_id"] == query["_id"]), None)

    async def distinct(self, field: str) -> list:
        return sorted({value for d in self.documents for value in d.get(field, [])})

    async def delete_many(self, query: dict):
        self.deleted.append(query)

        class Result:
            deleted_count = 3

        return Result()


def mongo(state: list[dict]) -> tuple[MongoFileRepository, FakeCollection]:
    files = FakeCollection()
    images = FakeCollection([{"_id": "p1", "files": ["a", "b"]}, {"_id": "p2", "files": ["b"]}])
    return MongoFileRepository(files, images=images, state=FakeCollection(state)), files


def test_deletes_the_photos_no_product_uses_before_that_date():
    repository, files = mongo([{"_id": "data", "revision": 4}])
    older_than = datetime(2026, 12, 14, tzinfo=UTC)
    assert asyncio.run(repository.delete_unused(older_than)) == 3
    # The same query as the Node service's cleanUpFiles.
    assert files.deleted == [{"_id": {"$nin": ["a", "b"]}, "createdAt": {"$lt": older_than}}]


def test_waits_while_a_save_is_left_halfway():
    pending = {"products": {"save": [], "remove": []}}
    repository, files = mongo([{"_id": "data", "revision": 5, "pending": pending}])
    assert asyncio.run(repository.delete_unused(datetime.now(UTC))) is None
    assert files.deleted == []


def test_deletes_with_no_state_yet():
    repository, files = mongo([])
    assert asyncio.run(repository.delete_unused(datetime.now(UTC))) == 3
    assert len(files.deleted) == 1


def test_only_photos_unused_for_a_day():
    repository = MemoryRepository()
    now = datetime(2026, 12, 15, 12, tzinfo=UTC)
    asyncio.run(FileService(repository, 100).clean_up(now))
    assert repository.cleanups == [now - timedelta(days=1)]


def test_cleans_up_when_it_starts():
    repository = MemoryRepository()
    with TestClient(create_app(settings(), repository), base_url="http://127.0.0.1:4310"):
        pass
    assert len(repository.cleanups) == 1


def test_cleanup_can_be_turned_off():
    repository = MemoryRepository()
    with TestClient(
        create_app(settings(cleanup_hours=0), repository), base_url="http://127.0.0.1:4310"
    ):
        pass
    assert repository.cleanups == []


class StopError(Exception):
    pass


def run_rounds(answers: list, hours: float = 24) -> list[float]:
    """Runs the cleanup loop for as many rounds as `answers`; returns each wait."""

    class Repository(MemoryRepository):
        async def delete_unused(self, older_than):
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

    waits: list[float] = []

    async def sleep(seconds: float) -> None:
        waits.append(seconds)
        if not answers:
            raise StopError

    with pytest.raises(StopError):
        asyncio.run(clean_up_every(FileService(Repository(), 100), hours, sleep))
    return waits


def test_repeats_every_day_and_sooner_after_a_problem(caplog):
    caplog.set_level("INFO", logger="ilusia_files_api")
    waits = run_rounds([2, ServerSelectionTimeoutError("down"), None, 0])
    day = 24 * 3600
    assert waits == [day, CLEANUP_RETRY_SECONDS, CLEANUP_RETRY_SECONDS, day]
    assert "Deleted 2 unused photos." in caplog.text
    assert "ServerSelectionTimeoutError" in caplog.text
    assert "down" not in caplog.text
    assert "left halfway" in caplog.text
