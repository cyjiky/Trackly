from sqlalchemy import DateTime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.orm import declared_attr
from datetime import datetime

from utils import camel_case_to_snake_case

# https://docs.sqlalchemy.org/en/21/orm/declarative_styles.html
class Base(DeclarativeBase):
    __abstract__ = True

    @declared_attr.directive
    def __tablename__(cls) -> str:
        return f"{camel_case_to_snake_case(cls.__name__)}s"
    
    type_annotation_map = {
        datetime: DateTime(timezone=True),
    }
