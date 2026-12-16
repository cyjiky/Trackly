from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from api import router as api_router, habit_router, olap_router
from core.config import settings
from core.models import db_helper

""" Don't touch!!! 
@asynccontextmanager
async def lifespan(app: FastAPI):
    # startup
    await db_helper.initialize_models()

    yield 
    
    # shutdown 
    print('dispose engine')
    await db_helper.dispose()
"""

app = FastAPI() # lifespan=lifespan
app.include_router(
    api_router, 
    prefix=settings.api.prefix
)
app.include_router(habit_router, prefix="/habit")
app.include_router(olap_router, prefix="/olap")

@app.get('/')
def hello_wold():
    return {'Hello': 'World'}

if __name__ == '__main__':
    uvicorn.run(
        'main:app',
        host=settings.run.host,
        port=settings.run.port, 
        reload=True
    )