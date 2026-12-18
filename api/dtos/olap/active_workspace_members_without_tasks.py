from ..base import BaseDTO
from ..workspace import Workspacerole


class ActiveWorkspaceMemberWithoutTasksDTO(BaseDTO):
    workspace_name: str
    nickname: str
    role: Workspacerole
