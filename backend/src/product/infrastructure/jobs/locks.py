"""Distributed concurrency lock for async jobs backed by Redis."""

from __future__ import annotations

import uuid

from redis.asyncio import Redis

from product.domain.jobs import JobTargetType

LOCK_KEY_PREFIX = "lock"

# Script Lua executado atomicamente no servidor Redis:
# só apaga a chave se o valor gravado ainda for igual ao `owner_job_id` que pediu a liberação.
RELEASE_LOCK_LUA_SCRIPT = """
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
else
    return 0
end
"""


def build_job_lock_key(target_type: JobTargetType, target_id: uuid.UUID) -> str:
    """Constrói a chave canônica de lock no Redis: `lock:{target_type}:{target_id}`."""
    return f"{LOCK_KEY_PREFIX}:{target_type.value}:{target_id}"


class RedisJobLockManager:
    """Gerencia locks distribuídos por recurso-alvo usando `SET NX EX` e compare-and-delete Lua."""

    def __init__(self, redis: Redis, *, default_ttl_seconds: int = 600) -> None:
        if default_ttl_seconds <= 0:
            raise ValueError("default_ttl_seconds deve ser maior que zero.")
        self._redis = redis
        self._default_ttl_seconds = default_ttl_seconds

    async def get_owner(
        self, *, target_type: JobTargetType, target_id: uuid.UUID
    ) -> str | None:
        """Retorna o `job_id` atualmente dono do lock, ou `None` se o alvo estiver livre."""
        key = build_job_lock_key(target_type, target_id)
        owner = await self._redis.get(key)
        return str(owner) if owner is not None else None

    async def acquire(
        self,
        *,
        target_type: JobTargetType,
        target_id: uuid.UUID,
        owner_job_id: uuid.UUID | str,
        ttl_seconds: int | None = None,
    ) -> bool:
        """Adquire atomicamente o lock do alvo via Redis `SET key value NX EX ttl`.
        """
        key = build_job_lock_key(target_type, target_id)
        if ttl_seconds is not None:
            ttl = ttl_seconds
        else:
            ttl = self._default_ttl_seconds
        if ttl <= 0:
            raise ValueError("ttl_seconds deve ser maior que zero.")
        acquired = await self._redis.set(key, str(owner_job_id), nx=True, ex=ttl)
        return bool(acquired)

    async def release(
        self,
        *,
        target_type: JobTargetType,
        target_id: uuid.UUID,
        owner_job_id: uuid.UUID | str,
    ) -> bool:
        """Libera o lock de forma segura apenas se ainda pertencer a `owner_job_id`."""
        key = build_job_lock_key(target_type, target_id)
        deleted = await self._redis.eval(
            RELEASE_LOCK_LUA_SCRIPT, 1, key, str(owner_job_id)
        )
        return bool(deleted)
