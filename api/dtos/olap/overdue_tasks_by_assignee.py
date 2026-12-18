from ..base import BaseDTO


class OverdueTasksByAssigneeDTO(BaseDTO):
    name: str | None = None
    email: str | None = None
    overdue_tasks: int
