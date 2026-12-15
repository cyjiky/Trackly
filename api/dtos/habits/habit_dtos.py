from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from ..base import BaseDTO, IdMixin, TimestampMixin, DeleteMixin
from .habit_categories_dtos import HabitCategoryResponseDTO

HabitStatus = Literal["ACTIVE", "PAUSED", "ARCHIVED", "DRAFT", "DROPPED", "FAILED"]


class HabitBase(BaseModel):
    name: str = Field(min_length=1, max_length=256)
    description: str | None = None
    category_id: int | None = None
    timezone: str = Field(min_length=1, max_length=32)
    frequency_days: list[int] = Field(
        default_factory=lambda: [1, 2, 3, 4, 5, 6, 7],
        min_length=1,
        max_length=7,
    )
    status: HabitStatus
    start_day: date | None = None
    end_day: date | None = None

    @model_validator(mode="after")
    def validate_frequency_and_dates(self) -> "HabitBase":
        if len(set(self.frequency_days)) != len(self.frequency_days):
            raise ValueError("frequency_days must not contain duplicate weekdays")
        if any(day < 1 or day > 7 for day in self.frequency_days):
            raise ValueError("frequency_days values must be between 1 and 7")
        if (
            self.start_day is not None
            and self.end_day is not None
            and self.end_day < self.start_day
        ):
            raise ValueError("end_day must be on or after start_day")
        return self


class HabitCreateDTO(HabitBase):
    timezone: str = Field(default="Etc/UTC", min_length=1, max_length=32)
    frequency_days: list[int] = Field(
        default_factory=lambda: [1, 2, 3, 4, 5, 6, 7],
        min_length=1,
        max_length=7,
    )
    status: HabitStatus = "ACTIVE"


class HabitUpdateDTO(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=256)
    description: str | None = None
    category_id: int | None = None
    timezone: str | None = Field(default=None, min_length=1, max_length=32)
    frequency_days: list[int] = Field(default=[], min_length=1, max_length=7)
    status: HabitStatus | None = None
    start_day: date | None = None
    end_day: date | None = None

    @model_validator(mode="after")
    def validate_frequency_and_dates(self) -> "HabitUpdateDTO":
        if len(set(self.frequency_days)) != len(self.frequency_days):
            raise ValueError("frequency_days must not contain duplicate weekdays")
        if any(not 1 <= day <= 7 for day in self.frequency_days):
            raise ValueError("frequency_days values must be between 1 and 7")
        if (
            self.start_day is not None
            and self.end_day is not None
            and self.end_day < self.start_day
        ):
            raise ValueError("end_day must be on or after start_day")
        return self


class HabitResponseDTO(HabitBase, IdMixin, TimestampMixin, DeleteMixin, BaseDTO):
    creator_id: int
    category: HabitCategoryResponseDTO | None = None
