import asyncio
from collections.abc import AsyncIterator
import uuid

import pytest
from redis.asyncio import Redis

from product.config import get_settings
from product.infrastructure.redis import close_redis_client, create_redis_client
from product.infrastructure.security.rate_limit import RateLimitResult, RedisRateLimiter
from product.infrastructure.security.sessions import (
    RedisSessionStore,
    build_session_key,
    hash_session_token,
)


@pytest.fixture
async def redis_client() -> AsyncIterator[Redis]:
    """Fornece um cliente Redis async conectado ao servidor local para testes."""
    client = create_redis_client(get_settings().redis_url)
    try:
        yield client
    finally:
        await close_redis_client(client)


async def test_session_store_create_get_and_revoke(redis_client: Redis) -> None:
    store = RedisSessionStore(redis_client, default_ttl_seconds=300)
    user_id = uuid.uuid4()

    raw_token, created = await store.create(user_id)
    redis_key = build_session_key(raw_token)

    try:
        assert created.user_id == user_id
        assert created.expires_at > created.created_at

        # Garante que a chave usa o hash SHA-256 e nunca o token bruto.
        assert redis_key == f"session:{hash_session_token(raw_token)}"
        assert raw_token not in redis_key
        assert await redis_client.exists(f"session:{raw_token}") == 0

        ttl = await redis_client.ttl(redis_key)
        assert 0 < ttl <= 300

        loaded = await store.get(raw_token)
        assert loaded is not None
        assert loaded.user_id == user_id
        assert loaded.created_at == created.created_at
        assert loaded.expires_at == created.expires_at

        # Revogação imediata deve invalidar a sessão na hora.
        await store.revoke(raw_token)
        assert await store.get(raw_token) is None
        assert await redis_client.exists(redis_key) == 0
    finally:
        await redis_client.delete(redis_key)


async def test_session_store_returns_none_for_unknown_token(redis_client: Redis) -> None:
    store = RedisSessionStore(redis_client)
    assert await store.get("token-que-nao-existe") is None


async def test_session_store_expires_automatically_via_ttl(redis_client: Redis) -> None:
    store = RedisSessionStore(redis_client, default_ttl_seconds=1)
    user_id = uuid.uuid4()

    raw_token, _ = await store.create(user_id)
    redis_key = build_session_key(raw_token)

    try:
        assert await store.get(raw_token) is not None
        await asyncio.sleep(1.2)
        assert await store.get(raw_token) is None
    finally:
        await redis_client.delete(redis_key)


async def test_rate_limiter_allows_within_limit_and_blocks_excess(
    redis_client: Redis,
) -> None:
    limiter = RedisRateLimiter(redis_client, max_attempts=3, window_seconds=60)
    key_a = f"test:{uuid.uuid4()}"
    key_b = f"test:{uuid.uuid4()}"
    redis_key_a = f"ratelimit:auth:{key_a}"
    redis_key_b = f"ratelimit:auth:{key_b}"

    try:
        r1 = await limiter.check_and_increment(key_a)
        assert isinstance(r1, RateLimitResult)
        assert r1.allowed is True
        assert r1.current_count == 1
        assert r1.remaining == 2
        assert r1.retry_after_seconds == 0

        r2 = await limiter.check_and_increment(key_a)
        assert r2.allowed is True
        assert r2.current_count == 2
        assert r2.remaining == 1

        r3 = await limiter.check_and_increment(key_a)
        assert r3.allowed is True
        assert r3.current_count == 3
        assert r3.remaining == 0

        # 4a tentativa excede o limite de 3 na janela.
        r4 = await limiter.check_and_increment(key_a)
        assert r4.allowed is False
        assert r4.current_count == 4
        assert r4.remaining == 0
        assert 1 <= r4.retry_after_seconds <= 60

        ttl = await redis_client.ttl(redis_key_a)
        assert 0 < ttl <= 60

        # Outra chave (ex.: outro IP/e-mail) deve continuar isolada e permitida.
        other = await limiter.check_and_increment(key_b)
        assert other.allowed is True
        assert other.current_count == 1
        assert other.remaining == 2
    finally:
        await redis_client.delete(redis_key_a, redis_key_b)


async def test_rate_limiter_resets_after_window_expires(redis_client: Redis) -> None:
    limiter = RedisRateLimiter(redis_client, max_attempts=1, window_seconds=1)
    key = f"test:{uuid.uuid4()}"
    redis_key = f"ratelimit:auth:{key}"

    try:
        first = await limiter.check_and_increment(key)
        assert first.allowed is True

        blocked = await limiter.check_and_increment(key)
        assert blocked.allowed is False
        assert blocked.retry_after_seconds >= 1

        await asyncio.sleep(1.2)

        after_reset = await limiter.check_and_increment(key)
        assert after_reset.allowed is True
        assert after_reset.current_count == 1
        assert after_reset.remaining == 0
    finally:
        await redis_client.delete(redis_key)
