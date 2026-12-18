from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from ..base import BaseDTO, IdMixin

HabitCompletionStatus = Literal[
    "COMPLETED",
    "SKIPPED",
    "MISSED",
    "PARTIALLY_COMPLETED",
]


class HabitCompletionBase(BaseModel):
    completed_at: datetime | None = None
    actual_value: int | None = Field(default=None, ge=0, le=32767)
    note: str | None = None
    status: HabitCompletionStatus = "COMPLETED"


class HabitCompletionCreateDTO(HabitCompletionBase):
    habit_id: int


class HabitCompletionUpdateDTO(BaseModel):
    completed_at: datetime | None = None
    actual_value: int | None = Field(default=None, ge=0, le=32767)
    note: str | None = None
    status: HabitCompletionStatus | None = None


class HabitCompletionResponseDTO(HabitCompletionBase, IdMixin, BaseDTO):
    habit_id: int
    # Not stored: the day of completed_at in the habit's timezone
    local_timestamp: date | None = None
