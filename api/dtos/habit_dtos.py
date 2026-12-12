from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

HabitStatus = Literal["ACTIVE", "PAUSED", "ARCHIVED", "DRAFT", "DROPPED", "FAILED"]
HabitCompletionStatus = Literal[
    "COMPLETED",
    "SKIPPED",
    "MISSED",
    "PARTIALLY_COMPLETED",
]


class DTOBaseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class HabitCategoryBase(DTOBaseModel):
    name: str = Field(min_length=1, max_length=256)
    color: str = Field(default="#fff9e2", pattern=r"^#[0-9A-Fa-f]{6}$")


class HabitCategoryCreateDTO(HabitCategoryBase):
    user_id: int


class HabitCategoryUpdateDTO(DTOBaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=256)
    color: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")


class HabitCategoryResponseDTO(HabitCategoryBase):
    id: int
    user_id: int
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None = None


class HabitBase(DTOBaseModel):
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
    creator_id: int
    timezone: str = Field(default="Etc/UTC", min_length=1, max_length=32)
    frequency_days: list[int] = Field(
        default_factory=lambda: [1, 2, 3, 4, 5, 6, 7],
        min_length=1,
        max_length=7,
    )
    status: HabitStatus = "ACTIVE"


class HabitUpdateDTO(DTOBaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=256)
    description: str | None = None
    creator_id: int | None = None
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


class HabitResponseDTO(HabitBase):
    id: int
    creator_id: int
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None = None
    category: HabitCategoryResponseDTO | None = None


class HabitCompletionBase(DTOBaseModel):
    local_timestamp: datetime
    completed_at: datetime | None = None
    actual_value: int | None = Field(default=None, ge=0, le=32767)
    note: str | None = None
    status: HabitCompletionStatus = "COMPLETED"


class HabitCompletionCreateDTO(HabitCompletionBase):
    habit_id: int


class HabitCompletionUpdateDTO(DTOBaseModel):
    local_timestamp: datetime | None = None
    completed_at: datetime | None = None
    actual_value: int | None = Field(default=None, ge=0, le=32767)
    note: str | None = None
    status: HabitCompletionStatus | None = None


class HabitCompletionResponseDTO(HabitCompletionBase):
    id: int
    habit_id: int


__all__ = (
    "HabitStatus",
    "HabitCompletionStatus",
    "DTOBaseModel",
    "HabitCategoryBase",
    "HabitCategoryCreateDTO",
    "HabitCategoryUpdateDTO",
    "HabitCategoryResponseDTO",
    "HabitBase",
    "HabitCreateDTO",
    "HabitUpdateDTO",
    "HabitResponseDTO",
    "HabitCompletionBase",
    "HabitCompletionCreateDTO",
    "HabitCompletionUpdateDTO",
    "HabitCompletionResponseDTO",
)
