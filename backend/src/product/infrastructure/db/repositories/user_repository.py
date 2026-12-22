import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from product.domain.auth import DuplicateEmailError, normalize_email
from product.infrastructure.db.models.user import User


class UserRepository:
    """Repositório assíncrono de persistência para a entidade `User` no PostgreSQL."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, *, name: str, email: str, password_hash: str) -> User:
        """Persiste um novo usuário com e-mail normalizado.

        Levanta `DuplicateEmailError` caso a constraint de unicidade `uq_users_email`
        seja violada, sem corromper o estado da transação externa.
        """
        normalized_email = normalize_email(email)
        user = User(
            name=name.strip(),
            email=normalized_email,
            password_hash=password_hash,
        )

        try:
            async with self._session.begin_nested():
                self._session.add(user)
                await self._session.flush()
        except IntegrityError as exc:
            orig = exc.orig
            sqlstate = getattr(orig, "sqlstate", None)
            if sqlstate == "23505" or "uq_users_email" in str(orig):
                raise DuplicateEmailError(normalized_email) from exc
            raise

        return user

    async def get_by_email(self, email: str) -> User | None:
        """Busca um usuário pelo e-mail normalizado (case-insensitive)."""
        normalized_email = normalize_email(email)
        stmt = select(User).where(User.email == normalized_email)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        """Busca um usuário pela chave primária UUID."""
        return await self._session.get(User, user_id)
