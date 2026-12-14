from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from ..base import BaseDTO, IdMixin, TimestampMixin, DeleteMixin
TaskStatus = Literal['OPEN', 'IN_PROGRESS', 'DONE', 'CLOSED', 'CANCELLED']

class TaskBase(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    assignee_id: int | None = None
    workspace_id: int | None = None
    category_id: int | None = None
    timezone: str = Field(min_length=1, max_length=32)
    status: TaskStatus
    priority: int | None = Field(default=None, gt=0)
    deadline: datetime | None = None

class TaskCreateDTO(TaskBase):
    timezone: str = Field(default='Etc/UTC', min_length=1, max_length=32)
    status: TaskStatus = 'OPEN'

class TaskUpdateDTO(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    assignee_id: int | None = None
    workspace_id: int | None = None
    category_id: int | None = None
    timezone: str | None = Field(default=None, min_length=1, max_length=32)
    status: TaskStatus | None = None
    priority: int | None = Field(default=None, gt=0)
    deadline: datetime | None = None

class TaskResponseDTO(TaskBase, IdMixin, TimestampMixin, DeleteMixin, BaseDTO):
    creator_id: int
