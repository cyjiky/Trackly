from typing import Literal

from pydantic import BaseModel, Field

from ..base import BaseDTO, IdMixin, TimestampMixin, DeleteMixin
WorkspaceStatus = Literal["ACTIVE", "ARCHIVED", "SUSPENDED"]

class WorkspaceBase(BaseModel):
    owner_id: int | None = None
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None 
    status: WorkspaceStatus

class WorkspaceCreateDTO(WorkspaceBase):
    status: WorkspaceStatus = "ACTIVE"

class WorkspaceUpdateDTO(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    status: WorkspaceStatus | None = None

class WorkspaceResponseDTO(WorkspaceBase, IdMixin, TimestampMixin, DeleteMixin, BaseDTO):
    owner_id: int 