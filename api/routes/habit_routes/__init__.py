from fastapi import APIRouter

# TODO
# from .habits import router as habit_router 
# from .habits_completions import router as habit_completions_router 
# from .categories import router as categories_router 

# router = APIRouter()

# router.include_router(
#     habit_router
# )
# router.include_router(
#     habit_completions_router,
#     prefix='/completions'
# )
# router.include_router(
#     categories_router,
#     prefix='/categories'
# )

from .habit_routes import habit_router

router = APIRouter(tags=["Habits"])

router.include_router(
    habit_router
)