import logging

from fastapi import Depends, HTTPException, Request, status
from redis.asyncio import Redis
from redis.exceptions import RedisError

from .redis import get_redis

logger = logging.getLogger(__name__)


def _get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def rate_limit(
    max_requests: int = 10,
    window_seconds: int = 60,
    scope: str | None = None,
):
    async def _check(
        request: Request,
        redis: Redis = Depends(get_redis),
    ) -> None:
        client_ip = _get_client_ip(request)
        bucket = scope if scope else request.url.path
        key = f"rt:{bucket}:{client_ip}"

        try:
            count = await redis.incr(key)
            if count == 1:
                await redis.expire(key, window_seconds)

            if count > max_requests:
                ttl = await redis.ttl(key)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Çok fazla istek gönderdiniz. Lütfen biraz bekleyin.",
                    headers={"Retry-After": str(max(ttl, 1))},
                )
        except RedisError as exc:
            logger.warning("Redis rate limit kontrolü başarısız (fail-open): %s", exc)

    return _check
