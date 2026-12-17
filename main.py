from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

import logging
import time

from api import router as api_router
from api.exception_handling import register_error_handlers
from core.config import settings
from core.models import db_helper


@asynccontextmanager
async def lifespan(app: FastAPI):
    # startup
    # await db_helper.initialize_models()
    yield 
    
    # shutdown
    await db_helper.dispose()


app = FastAPI(
    lifespan=lifespan
)

app.include_router(
    api_router, 
    prefix=settings.api.prefix
)

@app.get('/')
def hello_wold():
    return {'Hello': 'World'}

logging.Formatter.converter = time.gmtime  # log format marks timestamps as UTC ("Z")
logging.basicConfig(
    format=settings.logger.format,
    datefmt=settings.logger.datefmt,
    level=settings.logger.log_level,
)

register_error_handlers(app)

if __name__ == '__main__':
    uvicorn.run(
        'main:app',
        host=settings.run.host,
        port=settings.run.port, 
        reload=True
    )