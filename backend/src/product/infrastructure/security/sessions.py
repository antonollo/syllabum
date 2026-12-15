from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
import hashlib
import json
import secrets
import uuid

from redis.asyncio import Redis


@dataclass(frozen=True)
class SessionData:
    """Payload serializado no Redis para uma sessão autenticada."""

    user_id: uuid.UUID
    created_at: datetime
    expires_at: datetime

    def to_json(self) -> str:
        return json.dumps(
            {
                "user_id": str(self.user_id),
                "created_at": self.created_at.isoformat(),
                "expires_at": self.expires_at.isoformat(),
            }
        )

    @classmethod
    def from_json(cls, raw: str) -> "SessionData":
        data = json.loads(raw)
        return cls(
            user_id=uuid.UUID(data["user_id"]),
            created_at=datetime.fromisoformat(data["created_at"]),
            expires_at=datetime.fromisoformat(data["expires_at"]),
        )


def generate_session_token() -> str:
    """Gera um token opaco de alta entropia (256 bits) para enviar no cookie HttpOnly."""
    return secrets.token_urlsafe(32)


def hash_session_token(raw_token: str) -> str:
    """Retorna o hash SHA-256 hexadecimal do token de sessão.

    Guardamos apenas o hash no Redis (`session:{token_hash}`) para que um
    eventual vazamento de leitura do Redis não exponha tokens válidos.
    """
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def build_session_key(raw_token: str) -> str:
    """Monta a chave no formato `session:{sha256(raw_token)}` usada no Redis."""
    return f"session:{hash_session_token(raw_token)}"


class RedisSessionStore:
    """Gerencia criação, leitura e revogação de sessões server-side no Redis."""

    def __init__(self, redis: Redis, default_ttl_seconds: int = 604800) -> None:
        self._redis = redis
        self._default_ttl_seconds = default_ttl_seconds

    async def create(
        self,
        user_id: uuid.UUID,
        ttl_seconds: int | None = None,
    ) -> tuple[str, SessionData]:
        """Cria uma nova sessão no Redis com TTL e retorna `(raw_token, session_data)`."""
        ttl = ttl_seconds if ttl_seconds is not None else self._default_ttl_seconds
        raw_token = generate_session_token()
        now = datetime.now(UTC)
        session = SessionData(
            user_id=user_id, created_at=now, expires_at=now + timedelta(seconds=ttl)
        )
        await self._redis.set(build_session_key(raw_token), session.to_json(), ex=ttl)
        return (raw_token, session)

    async def get(self, raw_token: str) -> SessionData | None:
        """Recupera uma sessão ativa no Redis a partir do token bruto do cookie."""
        raw_value = await self._redis.get(build_session_key(raw_token))
        if not raw_value:
            return None
        return SessionData.from_json(raw_value)

    async def revoke(self, raw_token: str) -> None:
        """Revoga imediatamente uma sessão removendo sua chave do Redis (`DEL`)."""
        await self._redis.delete(build_session_key(raw_token))
