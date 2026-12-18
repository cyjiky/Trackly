from datetime import datetime

from pydantic import BaseModel, ConfigDict


class BaseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class IdMixin(BaseModel):
    id: int


class TimestampMixin(BaseModel):
    created_at: datetime
    updated_at: datetime


class DeleteMixin(BaseModel):
    deleted_at: datetime | None = None
