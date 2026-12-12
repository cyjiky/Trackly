from fastapi import APIRouter

habit_router = APIRouter(prefix="/habit")

@habit_router.get("/")
async def get_habits():
    pass

@habit_router.post("/")
async def create_habit():
    pass

@habit_router.patch("/")
async def update_habits():
    pass

@habit_router.delete("/")
async def delete_habits():
    """SOFT DELETE!"""
    pass

@habit_router.get("/completion")
async def get_completions():
    pass

@habit_router.post("/completion")
async def complete_habit():
    pass

@habit_router.delete("/completion")
async def incomplete_habit():
    """HARD DELETE, UPDATE STATUS"""
    pass

@habit_router.get("/category")
async def get_category():
    pass

@habit_router.post("/category")
async def create_category():
    pass

@habit_router.patch("/category")
async def update_category():
    pass

@habit_router.delete("/category")
async def delete_category():
    """UPDATE HABITS SUBJECTED BY TARGETED CATEGORY"""

__all__ = [
    "habit_router"
]