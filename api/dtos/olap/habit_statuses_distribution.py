from ..base import BaseDTO
from ..habits import HabitCompletionStatus


class HabitStatusDistributionDTO(BaseDTO):
    completion_status: HabitCompletionStatus
    completions: int
