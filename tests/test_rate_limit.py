from fastapi import Depends, FastAPI
from httpx import ASGITransport, AsyncClient
from redis.exceptions import RedisError

from app.core.rate_limit import rate_limit
from app.core.redis import get_redis


class FakeRedis:
    def __init__(self):
        self.counts: dict[str, int] = {}
        self.ttls: dict[str, int] = {}

    async def incr(self, key: str) -> int:
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key]

    async def expire(self, key: str, seconds: int) -> bool:
        self.ttls[key] = seconds
        return True

    async def ttl(self, key: str) -> int:
        return self.ttls.get(key, 60)


class BrokenRedis:
    async def incr(self, key: str) -> int:
        raise RedisError("connection refused")


def _make_test_app(max_requests: int = 3, window_seconds: int = 60) -> FastAPI:
    test_app = FastAPI()

    @test_app.post(
        "/ping",
        dependencies=[
            Depends(
                rate_limit(
                    max_requests=max_requests,
                    window_seconds=window_seconds,
                    scope="ping",
                )
            )
        ],
    )
    async def ping():
        return {"ok": True}

    return test_app


async def test_rate_limit_blocks_after_max_requests():
    test_app = _make_test_app(max_requests=3, window_seconds=60)
    fake_redis = FakeRedis()
    test_app.dependency_overrides[get_redis] = lambda: fake_redis

    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        for _ in range(3):
            res = await client.post("/ping", headers={"x-forwarded-for": "1.2.3.4"})
            assert res.status_code == 200

        blocked = await client.post("/ping", headers={"x-forwarded-for": "1.2.3.4"})
        assert blocked.status_code == 429
        assert blocked.headers.get("Retry-After") == "60"

        # Different IP should still be allowed
        other_ip = await client.post("/ping", headers={"x-forwarded-for": "5.6.7.8"})
        assert other_ip.status_code == 200


async def test_rate_limit_fails_open_when_redis_is_down():
    test_app = _make_test_app(max_requests=1, window_seconds=60)
    test_app.dependency_overrides[get_redis] = lambda: BrokenRedis()

    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post("/ping")
    assert res.status_code == 200
