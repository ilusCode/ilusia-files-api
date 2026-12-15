"""The rules for the photos: which types are accepted, how large, and their ids."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from app.repositories.files import FileRepository, StoredFile

# How old a photo no product uses must be to be deleted: enough to fill in and save its product.
UNUSED_FOR = timedelta(days=1)

IMAGE_TYPES = frozenset({"image/jpeg", "image/png", "image/webp", "image/gif", "image/avif"})


class InvalidFileError(ValueError):
    """What was sent cannot be saved as a photo."""


class FileTooLargeError(InvalidFileError):
    """It is larger than the limit."""


class MissingFileError(LookupError):
    """There is no photo with that id."""


def matches_type(content_type: str, data: bytes) -> bool:
    """Whether the first bytes are those of that image type, so nothing else passes for one."""
    match content_type:
        case "image/jpeg":
            return data.startswith(b"\xff\xd8\xff")
        case "image/png":
            return data.startswith(b"\x89PNG\r\n\x1a\n")
        case "image/gif":
            return data.startswith((b"GIF87a", b"GIF89a"))
        case "image/webp":
            return data[:4] == b"RIFF" and data[8:12] == b"WEBP"
        case "image/avif":
            # An ISO file whose brands, after `ftyp`, include avif or avis.
            return data[4:8] == b"ftyp" and any(b in data[8:64] for b in (b"avif", b"avis"))
    return False


def is_file_id(text: str) -> bool:
    try:
        return str(UUID(text)) == text
    except ValueError:
        return False


class FileService:
    def __init__(self, repository: FileRepository, max_size: int) -> None:
        self._repository = repository
        self._max_size = max_size

    @property
    def max_size(self) -> int:
        return self._max_size

    async def save(self, content_type: str, data: bytes) -> str:
        """Saves a photo and returns its new id."""
        if content_type not in IMAGE_TYPES:
            raise InvalidFileError("The content type is not valid.")
        if len(data) > self._max_size:
            raise FileTooLargeError("The content is too large.")
        if not matches_type(content_type, data):
            raise InvalidFileError("The content is not that type of image.")
        file_id = str(uuid4())
        await self._repository.insert(file_id, content_type, data)
        return file_id

    async def get(self, file_id: str) -> StoredFile:
        """The photo with that id; raises `MissingFileError` if there is none."""
        file = await self._repository.find(file_id) if is_file_id(file_id) else None
        if file is None:
            raise MissingFileError("Not found.")
        return file

    async def clean_up(self, now: datetime | None = None) -> int | None:
        """
        Deletes the photos no product has used for a day and returns how many; `None` if a save
        was left halfway and it waited for the next time.
        """
        return await self._repository.delete_unused((now or datetime.now(UTC)) - UNUSED_FOR)

    async def check(self) -> None:
        """Raises if the database cannot be reached."""
        await self._repository.ping()
