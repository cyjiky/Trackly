from typing import TYPE_CHECKING

from sqlalchemy.orm import relationship

from ..base import Base 
from ..mixins import (
    IntIdMixin,
)

if TYPE_CHECKING:
    from ..tasks import Task, TaskCategory

class Workspace(IntIdMixin, Base):
    tasks = relationship(
        'Task', 
        back_populates='workspace'
    )
    task_categories = relationship(
        'TaskCategory', 
        back_populates='workspace'
    )
    