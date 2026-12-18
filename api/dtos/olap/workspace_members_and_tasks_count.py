from ..base import BaseDTO


class WorkspaceMembersAndTasksCountDTO(BaseDTO):
    id: int
    name: str
    members_count: int
    tasks_count: int
