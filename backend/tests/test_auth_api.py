from collections.abc import AsyncIterator
import uuid

from httpx import ASGITransport, AsyncClient
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from product.api.dependencies import get_db_session
from product.config import Settings
from product.infrastructure.security.sessions import build_session_key
from product.main import create_app

ALLOWED_ORIGIN = "http://localhost:5173"


async def _cleanup_redis_auth_keys(app, tokens: list[str], rate_keys: list[str]) -> None:
    redis = app.state.redis
    keys_to_delete = [build_session_key(token) for token in tokens if token]
    keys_to_delete.extend(f"ratelimit:auth:{rk}" for rk in rate_keys)
    if keys_to_delete:
        await redis.delete(*keys_to_delete)


@pytest.fixture
async def auth_client(db_session: AsyncSession) -> AsyncIterator[tuple[AsyncClient, object]]:
    """Cliente HTTP async com app real (lifespan + Redis) e Postgres isolado via savepoint."""
    settings = Settings(
        cors_origins=ALLOWED_ORIGIN,
        auth_rate_limit_max_attempts=5,
        auth_rate_limit_window_seconds=60,
    )
    app = create_app(settings=settings)

    async def _override_db_session() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_db_session] = _override_db_session

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            yield client, app

    app.dependency_overrides.clear()


async def test_register_creates_user_sets_httponly_cookie_and_hides_password_hash(
    auth_client: tuple[AsyncClient, object],
) -> None:
    client, app = auth_client
    email = f"ana-{uuid.uuid4().hex[:8]}@example.com"
    tokens_to_clean: list[str] = []

    try:
        res = await client.post(
            "/api/v1/auth/register",
            headers={"Origin": ALLOWED_ORIGIN},
            json={
                "name": "  Ana Silva  ",
                "email": f"  {email.upper()} ",
                "password": "SenhaSuperSegura!2026",
            },
        )

        assert res.status_code == 201
        body = res.json()
        assert body["name"] == "Ana Silva"
        assert body["email"] == email
        assert "id" in body
        assert "created_at" in body
        assert "password_hash" not in body
        assert "password" not in body

        set_cookie = res.headers.get("set-cookie", "")
        assert "syllabum_session=" in set_cookie
        assert "httponly" in set_cookie.lower()
        assert "samesite=lax" in set_cookie.lower()

        token = client.cookies.get("syllabum_session")
        assert token is not None
        tokens_to_clean.append(token)

        # Sem precisar reenviar senha, a sessão recém-criada já autentica `/me`.
        me_res = await client.get("/api/v1/auth/me")
        assert me_res.status_code == 200
        assert me_res.json()["email"] == email
    finally:
        await _cleanup_redis_auth_keys(app, tokens_to_clean, [])


async def test_register_rejects_duplicate_email_with_conflict(
    auth_client: tuple[AsyncClient, object],
) -> None:
    client, app = auth_client
    email = f"dup-{uuid.uuid4().hex[:8]}@example.com"
    tokens_to_clean: list[str] = []

    try:
        first = await client.post(
            "/api/v1/auth/register",
            headers={"Origin": ALLOWED_ORIGIN},
            json={
                "name": "Conta Original",
                "email": email,
                "password": "SenhaOriginal!2026",
            },
        )
        assert first.status_code == 201
        token = client.cookies.get("syllabum_session")
        if token:
            tokens_to_clean.append(token)

        second = await client.post(
            "/api/v1/auth/register",
            headers={"Origin": ALLOWED_ORIGIN},
            json={
                "name": "Conta Duplicada",
                "email": f"  {email.upper()}  ",
                "password": "OutraSenha!2026",
            },
        )
        assert second.status_code == 409

        # Confirma que a conta original não foi sobrescrita.
        me_res = await client.get("/api/v1/auth/me")
        assert me_res.status_code == 200
        assert me_res.json()["name"] == "Conta Original"
    finally:
        await _cleanup_redis_auth_keys(app, tokens_to_clean, [])


async def test_register_rejects_weak_password_and_invalid_email(
    auth_client: tuple[AsyncClient, object],
) -> None:
    client, _ = auth_client

    weak = await client.post(
        "/api/v1/auth/register",
        headers={"Origin": ALLOWED_ORIGIN},
        json={
            "name": "Ana Silva",
            "email": "ana@example.com",
            "password": "123",
        },
    )
    assert weak.status_code == 422

    bad_email = await client.post(
        "/api/v1/auth/register",
        headers={"Origin": ALLOWED_ORIGIN},
        json={
            "name": "Ana Silva",
            "email": "email-invalido",
            "password": "SenhaValida!2026",
        },
    )
    assert bad_email.status_code == 422


async def test_login_valid_credentials_and_uniform_invalid_error(
    auth_client: tuple[AsyncClient, object],
) -> None:
    client, app = auth_client
    email = f"login-{uuid.uuid4().hex[:8]}@example.com"
    missing_email = f"missing-{uuid.uuid4().hex[:8]}@example.com"
    tokens_to_clean: list[str] = []
    rate_keys = [f"login:127.0.0.1:{email}", f"login:127.0.0.1:{missing_email}"]

    try:
        reg = await client.post(
            "/api/v1/auth/register",
            headers={"Origin": ALLOWED_ORIGIN},
            json={
                "name": "Bruno Costa",
                "email": email,
                "password": "SenhaCorreta!2026",
            },
        )
        assert reg.status_code == 201
        if tok := client.cookies.get("syllabum_session"):
            tokens_to_clean.append(tok)
        client.cookies.clear()

        # E-mail inexistente vs. senha errada devem retornar erro 401 idêntico.
        bad_email_res = await client.post(
            "/api/v1/auth/login",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"email": missing_email, "password": "QualquerSenha!2026"},
        )
        bad_pass_res = await client.post(
            "/api/v1/auth/login",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"email": email, "password": "SenhaErrada!2026"},
        )
        assert bad_email_res.status_code == 401
        assert bad_pass_res.status_code == 401
        assert bad_email_res.json() == bad_pass_res.json()

        # Credenciais válidas emitem nova sessão e cookie HttpOnly.
        ok_res = await client.post(
            "/api/v1/auth/login",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"email": email.upper(), "password": "SenhaCorreta!2026"},
        )
        assert ok_res.status_code == 200
        assert ok_res.json()["email"] == email
        assert "password_hash" not in ok_res.json()

        set_cookie = ok_res.headers.get("set-cookie", "")
        assert "httponly" in set_cookie.lower()
        assert "samesite=lax" in set_cookie.lower()

        if tok := client.cookies.get("syllabum_session"):
            tokens_to_clean.append(tok)

        me_res = await client.get("/api/v1/auth/me")
        assert me_res.status_code == 200
        assert me_res.json()["name"] == "Bruno Costa"
    finally:
        await _cleanup_redis_auth_keys(app, tokens_to_clean, rate_keys)


async def test_logout_revokes_session_immediately_and_clears_cookie(
    auth_client: tuple[AsyncClient, object],
) -> None:
    client, app = auth_client
    email = f"logout-{uuid.uuid4().hex[:8]}@example.com"

    reg = await client.post(
        "/api/v1/auth/register",
        headers={"Origin": ALLOWED_ORIGIN},
        json={
            "name": "Carla Dias",
            "email": email,
            "password": "SenhaSegura!2026",
        },
    )
    assert reg.status_code == 201
    old_token = client.cookies.get("syllabum_session")
    assert old_token is not None

    try:
        logout_res = await client.post(
            "/api/v1/auth/logout",
            headers={"Origin": ALLOWED_ORIGIN},
        )
        assert logout_res.status_code == 204
        assert "max-age=0" in logout_res.headers.get("set-cookie", "").lower()

        # Requisitar `/me` normalmente deve falhar com 401.
        assert (await client.get("/api/v1/auth/me")).status_code == 401

        # Reutilizar o token antigo manualmente (replay) também deve ser rejeitado pelo Redis!
        replay_res = await client.get(
            "/api/v1/auth/me",
            headers={"Cookie": f"syllabum_session={old_token}"},
        )
        assert replay_res.status_code == 401
    finally:
        await _cleanup_redis_auth_keys(app, [old_token], [])


async def test_login_rate_limiting_throttles_excessive_attempts(
    db_session: AsyncSession,
) -> None:
    settings = Settings(
        cors_origins=ALLOWED_ORIGIN,
        auth_rate_limit_max_attempts=3,
        auth_rate_limit_window_seconds=30,
    )
    app = create_app(settings=settings)

    async def _override_db_session() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_db_session] = _override_db_session
    email = f"brute-{uuid.uuid4().hex[:8]}@example.com"
    rate_key = f"login:127.0.0.1:{email}"

    async with app.router.lifespan_context(app):
        try:
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://testserver") as client:
                for _ in range(3):
                    attempt = await client.post(
                        "/api/v1/auth/login",
                        headers={"Origin": ALLOWED_ORIGIN},
                        json={"email": email, "password": "SenhaErrada!2026"},
                    )
                    assert attempt.status_code == 401

                blocked = await client.post(
                    "/api/v1/auth/login",
                    headers={"Origin": ALLOWED_ORIGIN},
                    json={"email": email, "password": "SenhaErrada!2026"},
                )
                assert blocked.status_code == 429
                retry_after = int(blocked.headers["retry-after"])
                assert 1 <= retry_after <= 30
        finally:
            await _cleanup_redis_auth_keys(app, [], [rate_key])

    app.dependency_overrides.clear()


async def test_unauthenticated_request_to_protected_route_rejected(
    auth_client: tuple[AsyncClient, object],
) -> None:
    client, _ = auth_client

    assert (await client.get("/api/v1/auth/me")).status_code == 401
    assert (
        await client.get(
            "/api/v1/auth/me",
            headers={"Cookie": "syllabum_session=token-forjado"},
        )
    ).status_code == 401
    assert (
        await client.post(
            "/api/v1/auth/logout",
            headers={"Origin": ALLOWED_ORIGIN},
        )
    ).status_code == 401


async def test_csrf_middleware_blocks_untrusted_origin_and_missing_origin_with_cookie(
    auth_client: tuple[AsyncClient, object],
) -> None:
    client, app = auth_client
    email = f"csrf-{uuid.uuid4().hex[:8]}@example.com"
    tokens_to_clean: list[str] = []

    try:
        # 1. Origin malicioso em POST sem cookie já é bloqueado com 403.
        evil_login = await client.post(
            "/api/v1/auth/login",
            headers={"Origin": "https://evil.example"},
            json={"email": email, "password": "SenhaQualquer!2026"},
        )
        assert evil_login.status_code == 403

        # 2. Registra usuário e obtém cookie de sessão.
        reg = await client.post(
            "/api/v1/auth/register",
            headers={"Origin": ALLOWED_ORIGIN},
            json={
                "name": "Daniela Souza",
                "email": email,
                "password": "SenhaSegura!2026",
            },
        )
        assert reg.status_code == 201
        if tok := client.cookies.get("syllabum_session"):
            tokens_to_clean.append(tok)

        # 3. POST autenticado com Origin malicioso -> 403.
        evil_logout = await client.post(
            "/api/v1/auth/logout",
            headers={"Origin": "https://evil.example"},
        )
        assert evil_logout.status_code == 403

        # 4. POST autenticado com cookie mas sem Origin nem Referer -> 403.
        no_origin_logout = await client.post("/api/v1/auth/logout")
        assert no_origin_logout.status_code == 403

        # 5. POST autenticado com Referer permitido -> 204.
        valid_referer_logout = await client.post(
            "/api/v1/auth/logout",
            headers={"Referer": f"{ALLOWED_ORIGIN}/settings"},
        )
        assert valid_referer_logout.status_code == 204
    finally:
        await _cleanup_redis_auth_keys(app, tokens_to_clean, [])
