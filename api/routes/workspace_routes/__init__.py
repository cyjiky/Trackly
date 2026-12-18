from fastapi import APIRouter

from .workspace import router as workspaces_router 
from .workspace_members import router as workspace_members_router

router = APIRouter(tags=["Workspaces"])

router.include_router(
    workspaces_router,
)

router.include_router(
    workspace_members_router, 
    prefix='/members'
)
