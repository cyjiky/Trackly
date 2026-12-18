from fastapi import APIRouter

from .categories import router as categories_router
from .tasks import router as task_router

router = APIRouter(tags=["Tasks"])

router.include_router(
    categories_router,
    prefix='/category',
)

router.include_router(
    task_router,
)
