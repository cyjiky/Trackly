from ..base import Base
from ..mixins import (
    IntIdMixin
)

class WorkspaceMembers(IntIdMixin, Base):
    __tablename__ = "workspace_members"
