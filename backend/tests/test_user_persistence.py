import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from product.domain.auth import (
    DuplicateEmailError,
    WeakPasswordError,
    normalize_email,
    validate_password_policy,
)
from product.infrastructure.db.repositories.user_repository import UserRepository
from product.infrastructure.security.password import hash_password, verify_password


def test_password_hashing_uses_argon2id_with_unique_salts() -> None:
    plain = "SenhaSuperSegura!2026"

    hash_a = hash_password(plain)
    hash_b = hash_password(plain)

    assert hash_a != plain
    assert hash_a.startswith("$argon2id$")
    assert hash_b.startswith("$argon2id$")
    assert hash_a != hash_b
    assert verify_password(plain, hash_a) is True
    assert verify_password(plain, hash_b) is True
    assert verify_password("SenhaErrada!2026", hash_a) is False


def test_normalize_email_and_password_policy() -> None:
    assert normalize_email("  Ana.Silva@Example.COM  ") == "ana.silva@example.com"

    validate_password_policy("segura123")

    with pytest.raises(WeakPasswordError):
        validate_password_policy("1234567")

    with pytest.raises(WeakPasswordError):
        validate_password_policy("        ")


async def test_user_repository_creates_and_fetches_normalized_user(
    db_session: AsyncSession,
) -> None:
    repo = UserRepository(db_session)
    hashed = hash_password("SenhaSegura!2026")

    created = await repo.create(
        name="  Ana Silva  ",
        email="  Ana.Silva@Example.COM ",
        password_hash=hashed,
    )

    assert isinstance(created.id, uuid.UUID)
    assert created.name == "Ana Silva"
    assert created.email == "ana.silva@example.com"
    assert created.password_hash == hashed
    assert created.created_at is not None
    assert created.updated_at is not None

    fetched_by_email = await repo.get_by_email("ANA.SILVA@example.com")
    assert fetched_by_email is not None
    assert fetched_by_email.id == created.id

    fetched_by_id = await repo.get_by_id(created.id)
    assert fetched_by_id is not None
    assert fetched_by_id.email == "ana.silva@example.com"


async def test_user_repository_rejects_duplicate_email_without_overwriting(
    db_session: AsyncSession,
) -> None:
    repo = UserRepository(db_session)
    original_hash = hash_password("PrimeiraSenha!2026")
    intruder_hash = hash_password("SegundaSenha!2026")

    original = await repo.create(
        name="Ana Original",
        email="ana@example.com",
        password_hash=original_hash,
    )

    with pytest.raises(DuplicateEmailError):
        await repo.create(
            name="Ana Duplicada",
            email="  ANA@Example.COM ",
            password_hash=intruder_hash,
        )

    persisted = await repo.get_by_email("ana@example.com")
    assert persisted is not None
    assert persisted.id == original.id
    assert persisted.name == "Ana Original"
    assert persisted.password_hash == original_hash
