from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from .core.database import get_db

app = FastAPI()


@app.get("/")
async def root():
    return {"message": "Support Agent API Root Endpoint"}


@app.get("/health")
async def health(db: AsyncSession = Depends(get_db)):
    result = await db.execute(text("SELECT 1"))
    return {"database": result.scalar_one_or_none()}
