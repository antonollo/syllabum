from functools import lru_cache

from sqlalchemy.ext.asyncio import AsyncSession

from product.domain.auth import (
    InvalidCredentialsError,
    RateLimitExceededError,
    UnauthenticatedError,
    normalize_email,
    validate_email_format,
    validate_name,
    validate_password_policy,
)
from product.infrastructure.db.models.user import User
from product.infrastructure.db.repositories.user_repository import UserRepository
from product.infrastructure.security import (
    RedisRateLimiter,
    RedisSessionStore,
    hash_password,
    verify_password,
)


@lru_cache(maxsize=1)
def _get_dummy_password_hash() -> str:
    """Hash Argon2id fixo usado para equalizar o tempo de resposta quando o e-mail não existe."""
    return hash_password("syllabum-dummy-timing-guard")


class AuthService:
    """Casos de uso de autenticação server-side com sessões no Redis."""

    def __init__(
        self,
        *,
        session: AsyncSession,
        session_store: RedisSessionStore,
        rate_limiter: RedisRateLimiter,
    ) -> None:
        self._session = session
        self._users = UserRepository(session)
        self._session_store = session_store
        self._rate_limiter = rate_limiter

    async def register(
        self,
        *,
        name: str,
        email: str,
        password: str,
    ) -> tuple[User, str]:
        """Cadastra novo usuário com senha hasheada em Argon2id e abre sessão inicial."""
        cleaned_name = validate_name(name)
        normalized_email = validate_email_format(email)
        validate_password_policy(password)

        password_hash = hash_password(password)
        user = await self._users.create(
            name=cleaned_name,
            email=normalized_email,
            password_hash=password_hash,
        )
        await self._session.commit()

        raw_token, _ = await self._session_store.create(user.id)
        return user, raw_token

    async def login(
        self,
        *,
        email: str,
        password: str,
        client_ip: str,
    ) -> tuple[User, str]:
        """Autentica credenciais com proteção de rate limit e erro uniforme."""
        normalized_email = normalize_email(email)
        rate_key = f"login:{client_ip}:{normalized_email}"
        limit = await self._rate_limiter.check_and_increment(rate_key)
        if not limit.allowed:
            raise RateLimitExceededError(limit.retry_after_seconds)

        user = await self._users.get_by_email(normalized_email)
        if user is None:
            # Executa verificação Argon2id dummy para evitar timing attack de enumeração de e-mail.
            verify_password(password, _get_dummy_password_hash())
            raise InvalidCredentialsError()

        if not verify_password(password, user.password_hash):
            raise InvalidCredentialsError()

        raw_token, _ = await self._session_store.create(user.id)
        return user, raw_token

    async def logout(self, *, raw_token: str | None) -> None:
        """Revoga imediatamente a sessão no Redis."""
        if raw_token:
            await self._session_store.revoke(raw_token)

    async def get_authenticated_user(self, *, raw_token: str | None) -> User:
        """Resolve o usuário autenticado a partir do token de sessão do cookie HttpOnly."""
        if not raw_token:
            raise UnauthenticatedError()

        session_data = await self._session_store.get(raw_token)
        if session_data is None:
            raise UnauthenticatedError()

        user = await self._users.get_by_id(session_data.user_id)
        if user is None:
            await self._session_store.revoke(raw_token)
            raise UnauthenticatedError()

        return user
