from ..base import BaseDTO


class UserTaskLoadOverWorkspaceDTO(BaseDTO):
    name: str | None = None
    email: str | None = None
    assigned_tasks: int
    created_tasks: int
    average_assigned_tasks: float
    deviation_from_avg_tasks_assigned: float
