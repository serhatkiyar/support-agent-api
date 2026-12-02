import secrets

from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader

from .config import settings

api_key_header = APIKeyHeader(name="X-Admin-Key", auto_error=False)


async def require_admin(api_key: str | None = Security(api_key_header)) -> None:
    if api_key == None or not secrets.compare_digest(settings.ADMIN_API_KEY, api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Geçersiz veya eksik Admin API anahtarı.",
        )
