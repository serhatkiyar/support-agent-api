from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from .core.database import get_db
from .core.redis import get_redis
from .errors import AppError
from .routers.v1 import conversations, documents, tickets, users

app = FastAPI()
app.include_router(users.router)
app.include_router(documents.router)
app.include_router(tickets.router)
app.include_router(conversations.router)


@app.exception_handler(AppError)
async def base_exception_handler(
    request: Request,
    exc: AppError,
):
    return JSONResponse(
        status_code=exc.status_code,
        content={"message": exc.detail},
    )


@app.get("/")
async def root():
    return {"message": "Support Agent API Root Endpoint"}


@app.get("/health")
async def health(
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
):
    result = await db.execute(text("SELECT 1"))
    return {
        "database": result.scalar_one_or_none(),
        "redis": await redis.ping(),
    }
