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

    async def delete_unused(self, older_than: datetime) -> int | None: ...


class MongoFileRepository:
    """
    Each photo is a document `{_id, type, data, createdAt}`, the same shape the Node service and
    the backups use, so either can read what the other saved.

    `images` is the app's collection that lists each product's photos (`{_id, id, files, order}`)
    and `state` the one that holds the data's revision and any save left halfway.
    """

    def __init__(self, collection: Any, images: Any, state: Any) -> None:
        self._collection = collection
        self._images = images
        self._state = state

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

    async def delete_unused(self, older_than: datetime) -> int | None:
        """
        Deletes the photos no product uses that were saved before `older_than`, as the Node
        service did, and returns how many. A photo just uploaded is not in `images` until its
        product is saved, hence the age. While a save is left halfway, whose photos are not in
        `images` yet, it deletes nothing and returns `None`: the service that finishes the save
        is the one that knows them.
        """
        state = await self._state.find_one({"_id": "data"}, {"pending": 1})
        if state is not None and state.get("pending"):
            return None
        used = await self._images.distinct("files")
        result = await self._collection.delete_many(
            {"_id": {"$nin": used}, "createdAt": {"$lt": older_than}}
        )
        return result.deleted_count
