from dataclasses import dataclass
from redis.asyncio import Redis

@dataclass(frozen=True)
class RateLimitResult:
    """Contrato público para Rate Limit"""

    allowed: bool
    current_count: int
    remaining: int
    retry_after_seconds: int


class RedisRateLimiter:
    def __init__(
        self, redis: Redis, max_attempts: int = 5, window_seconds: int = 60
    ) -> None:
        self._redis = redis
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds

    async def check_and_increment(self, key: str) -> RateLimitResult:
        redis_key = f"ratelimit:auth:{key}"
        count = await self._redis.incr(redis_key)
        ttl = await self._redis.ttl(redis_key)
        if count == 1 or ttl == -1:
            await self._redis.expire(redis_key, self.window_seconds)
        allowed = count <= self.max_attempts
        if not allowed:
            retry_after_seconds = ttl
            retry_after_seconds = max(1, retry_after_seconds)
        else:
            retry_after_seconds = 0
        remaining = max(0, self.max_attempts - count)
        return RateLimitResult(
            allowed=allowed,
            current_count=count,
            remaining=remaining,
            retry_after_seconds=retry_after_seconds,
        )
