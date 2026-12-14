from ..base import Base 
from ..mixins import (
    CreatedAtMixin,
    DeletedAtMixin,
    IntIdMixin,
    UpdatedAtMixin,
)

class TaskCategory(IntIdMixin, CreatedAtMixin, UpdatedAtMixin, DeletedAtMixin, Base):
    __tablename__ = 'task_categories'