from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from ..base import BaseDTO
WorkspaceStatus = Literal["ACTIVE", "INVITED", "DEACTIVATED", "ARCHIVED"]
Workspacerole = Literal["ADMIN", "OWNER", "MEMBER", "GUEST"]
class WorkspaceMembersBase(BaseModel):
    user_id: int
    role: Workspacerole
    status: WorkspaceStatus

class WorkspaceMembersCreateDTO(WorkspaceMembersBase):
    # workspace_id comes from the URL
    role: Workspacerole = "MEMBER"
    status: WorkspaceStatus = "ACTIVE"

class WorkspaceMembersUpdateDTO(BaseModel):
    role: Workspacerole | None = None
    status: WorkspaceStatus | None = None

class WorkspaceMembersResponseDTO(WorkspaceMembersBase, BaseDTO):
    # workspace_members has a composite key and no id/created_at/deleted_at
    workspace_id: int
    joined_at: datetime
