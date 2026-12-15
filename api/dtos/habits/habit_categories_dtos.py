from typing import Annotated

from pydantic import BaseModel, Field

from ..base import BaseDTO, IdMixin, TimestampMixin, DeleteMixin

HexColor = Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")]


class HabitCategoryBase(BaseModel):
    name: str = Field(min_length=1, max_length=256)
    color: HexColor = "#fff9e2"


class HabitCategoryCreateDTO(HabitCategoryBase):
    pass


class HabitCategoryUpdateDTO(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=256)
    color: HexColor | None = None


class HabitCategoryResponseDTO(HabitCategoryBase, IdMixin, TimestampMixin, DeleteMixin, BaseDTO):
    user_id: int
