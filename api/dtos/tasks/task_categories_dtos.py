from typing import Annotated
from pydantic import BaseModel, Field

from ..base import BaseDTO, IdMixin, TimestampMixin, DeleteMixin

HexColor = Annotated[str, Field(max_length=8, pattern=r"^#[0-9A-Fa-f]{6}$")]

class TaskCategoryBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    color: HexColor = '#f8f8f8'
    workspace_id: int | None = None

class TaskCategoryCreateDTO(TaskCategoryBase):
    pass

class TaskCategoryUpdateDTO(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    color: HexColor | None = None
    workspace_id: int | None = None

class TaskCategoryResponseDTO(TaskCategoryBase, IdMixin, TimestampMixin, DeleteMixin, BaseDTO):
    creator_id: int
