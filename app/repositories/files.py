"""Where the photos are kept: MongoDB's `files` collection, shared with the rest of Ilusia."""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

from bson import Binary


@dataclass(frozen=True)
class StoredFile:
    content_type: str
    data: bytes


class FileRepository(Protocol):
    async def insert(self, file_id: str, content_type: str, data: bytes) -> None: ...

    async def find(self, file_id: str) -> StoredFile | None: ...

    async def ping(self) -> None: ...


class MongoFileRepository:
    """
    Each photo is a document `{_id, type, data, createdAt}`, the same shape the Node service and
    the backups use, so either can read what the other saved.
    """

    def __init__(self, collection: Any) -> None:
        self._collection = collection

    async def insert(self, file_id: str, content_type: str, data: bytes) -> None:
        await self._collection.insert_one(
            {
                "_id": file_id,
                "type": content_type,
                "data": Binary(data),
                "createdAt": datetime.now(UTC),
            }
        )

    async def find(self, file_id: str) -> StoredFile | None:
        document = await self._collection.find_one({"_id": file_id})
        if document is None:
            return None
        return StoredFile(content_type=document["type"], data=bytes(document["data"]))

    async def ping(self) -> None:
        await self._collection.database.client.admin.command("ping")
