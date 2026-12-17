from typing import Annotated

from fastapi import Path, Query

IdPath = Annotated[int, Path(ge=1)]
IdQueryOptional = Annotated[int | None, Query(ge=1)]

__all__ = (
    "IdPath",
    "IdQueryOptional"
)
