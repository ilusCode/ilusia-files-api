from pydantic import BaseModel


class FileCreated(BaseModel):
    id: str


class ErrorMessage(BaseModel):
    error: str


class Health(BaseModel):
    status: str
