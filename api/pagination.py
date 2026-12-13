from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Query

from core.config import settings


@dataclass(frozen=True)
class PaginationParams:
    page: int
    page_size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size

    @property
    def limit(self) -> int:
        return self.page_size


def get_pagination(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[
        int, Query(ge=1)
    ] = settings.pagination.page_size,
) -> PaginationParams:
    return PaginationParams(page=page, page_size=page_size)


PaginationDependency = Annotated[PaginationParams, Depends(get_pagination)]

__all__ = (
    "PaginationParams",
    "PaginationDependency",
    "get_pagination",
)
