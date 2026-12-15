import asyncio
from datetime import UTC, datetime

import pytest
from bson import Binary

from app.repositories.files import MongoFileRepository, StoredFile
from app.services.files import FileService, InvalidFileError, MissingFileError, matches_type
from tests.conftest import JPEG, PNG, MemoryRepository


def test_recognizes_each_image_type():
    assert matches_type("image/png", PNG)
    assert matches_type("image/jpeg", JPEG)
    assert matches_type("image/gif", b"GIF89a....")
    assert matches_type("image/webp", b"RIFF\x00\x00\x00\x00WEBPVP8 ")
    assert matches_type("image/avif", b"\x00\x00\x00\x1cftypavif\x00\x00\x00\x00mif1")
    assert not matches_type("image/png", JPEG)
    assert not matches_type("image/webp", b"RIFF\x00\x00\x00\x00WAVE")
    assert not matches_type("image/avif", b"\x00\x00\x00\x1cftypheic")
    assert not matches_type("text/html", b"<html>")


def test_service_rules():
    service = FileService(MemoryRepository(), max_size=100)
    file_id = asyncio.run(service.save("image/png", PNG))
    assert asyncio.run(service.get(file_id)) == StoredFile("image/png", PNG)
    with pytest.raises(InvalidFileError):
        asyncio.run(service.save("image/png", b""))
    with pytest.raises(MissingFileError):
        asyncio.run(service.get("missing"))


class FakeCollection:
    def __init__(self) -> None:
        self.documents: list[dict] = []

    async def insert_one(self, document: dict) -> None:
        self.documents.append(document)

    async def find_one(self, query: dict) -> dict | None:
        return next((d for d in self.documents if d["_id"] == query["_id"]), None)


def test_mongo_documents_keep_the_shape_the_node_service_uses():
    collection = FakeCollection()
    repository = MongoFileRepository(collection, images=None, state=None)
    asyncio.run(repository.insert("abc", "image/png", PNG))

    [document] = collection.documents
    assert set(document) == {"_id", "type", "data", "createdAt"}
    assert document["_id"] == "abc"
    assert document["type"] == "image/png"
    assert isinstance(document["data"], Binary)
    assert document["createdAt"].tzinfo is UTC
    assert document["createdAt"] <= datetime.now(UTC)

    # One saved by the Node service reads the same.
    collection.documents.append({"_id": "old", "type": "image/jpeg", "data": JPEG})
    assert asyncio.run(repository.find("old")) == StoredFile("image/jpeg", JPEG)
    assert asyncio.run(repository.find("none")) is None
