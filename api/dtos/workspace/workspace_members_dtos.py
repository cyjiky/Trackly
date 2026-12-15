from typing import Literal

from pydantic import BaseModel, Field

from ..base import BaseDTO, IdMixin, TimestampMixin, DeleteMixin
WorkspaceStatus = Literal["ACTIVE", "INVITED", "DEACTIVATED", "ARCHIVED"]
Workspacerole = Literal["ADMIN", "OWNER", "MEMBER", "GUEST"]
class WorkspaceMembersBase(BaseModel):
    user_id: int | None = None
    workspace_id: int | None = None
    role: Workspacerole
    status: WorkspaceStatus

class WorkspaceMembersCreateDTO(WorkspaceMembersBase):
    role: Workspacerole
    status: WorkspaceStatus

class WorkspaceMembersUpdateDTO(BaseModel):
    role: Workspacerole | None = None
    status: WorkspaceStatus | None = None

class WorkspaceMembersResponseDTO(WorkspaceMembersBase, IdMixin, TimestampMixin, DeleteMixin, BaseDTO):
    user_id: int