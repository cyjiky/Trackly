from fastapi import APIRouter

from core.config import settings 

from .auth_routes import router as auth_router
from .user_routes import router as users_router
from .habit_routes import router as habits_router
from .task_routes import router as tasks_router
from .workspace_routes import router as workspace_router
from .olap_routes import router as olap_router

router = APIRouter()

router.include_router(
    auth_router,
    prefix=settings.api.auth
)

router.include_router(
    users_router,
    prefix=settings.api.users
)

router.include_router(
    habits_router, 
    prefix=settings.api.habits
)

router.include_router(
    tasks_router, 
    prefix=settings.api.tasks
)
router.include_router(
    workspace_router,
    prefix=settings.api.workspaces
)
router.include_router(
    olap_router,
    prefix=settings.api.olap
)
