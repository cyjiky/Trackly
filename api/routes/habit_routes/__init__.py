from fastapi import APIRouter

from .categories import router as categories_router
from .habits import router as habits_router
from .habits_completions import router as habit_completions_router

router = APIRouter(tags=["Habits"])

# Static-path routers go before habits_router, so that e.g. "/category"
# is not captured by "/{habit_id}".
router.include_router(
    categories_router,
    prefix="/category",
)
router.include_router(
    habit_completions_router,
)
router.include_router(
    habits_router,
)
