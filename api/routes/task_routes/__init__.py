from fastapi import APIRouter

from .tasks import router as task_router 
from .categories import router as categories_router 

router = APIRouter(tags=["Tasks"])

router.include_router(
    task_router
)

router.include_router(
    categories_router,
    prefix='/category'
)
