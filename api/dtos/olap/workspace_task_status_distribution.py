from ..base import BaseDTO
from ..tasks import TaskStatus


class WorkspaceTaskStatusDistributionDTO(BaseDTO):
    status: TaskStatus
    tasks: int
