"""Integration tests covering `specs/briefing-and-proposals/spec.md` end-to-end via REST + ARQ worker."""

from __future__ import annotations

from collections.abc import AsyncIterator
import uuid

from httpx import ASGITransport, AsyncClient
import pytest
from sqlalchemy import delete

from ai_engine import FakeLearningEngineAdapter
from product.config import Settings
from product.domain.jobs import JobTargetType
from product.infrastructure.db.models.user import User
from product.infrastructure.jobs import RedisJobLockManager, build_job_lock_key
from product.infrastructure.security.sessions import build_session_key
from product.infrastructure.worker import (
    persist_feedback_revision_result,
    persist_initial_proposal_result,
    run_feedback_revision_job,
    run_initial_proposal_job,
)
from product.main import create_app

ALLOWED_ORIGIN = "http://localhost:5173"


def _valid_briefing_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "topic": "React + TypeScript com Vite",
        "practical_goal": "Construir uma SPA autenticada com polling de jobs assíncronos",
        "prior_knowledge": "JavaScript moderno, HTML/CSS e consumo básico de APIs REST",
        "stack_context": "React 19, TypeScript, Vite, TailwindCSS, TanStack Query",
        "project_scale": "SMALL",
        "additional_notes": "Evitar Next.js ou SSR nesta fase",
    }
    payload.update(overrides)
    return payload


async def _cleanup_user(session_factory, user_id: uuid.UUID) -> None:
    async with session_factory() as session:
        await session.execute(delete(User).where(User.id == user_id))
        await session.commit()


async def _cleanup_arq_job(arq_pool, job_id: uuid.UUID) -> None:
    await arq_pool.zrem("arq:queue", str(job_id))
    await arq_pool.delete(f"arq:job:{job_id}", f"arq:result:{job_id}")


async def _register_user(
    client: AsyncClient,
    *,
    name: str,
    prefix: str,
) -> tuple[uuid.UUID, str]:
    response = await client.post(
        "/api/v1/auth/register",
        headers={"Origin": ALLOWED_ORIGIN},
        json={
            "name": name,
            "email": f"{prefix}-{uuid.uuid4().hex[:8]}@example.com",
            "password": "SenhaSuperSegura!2026",
        },
    )
    assert response.status_code == 201
    user_id = uuid.UUID(response.json()["id"])
    session_token = client.cookies.get("syllabum_session")
    assert session_token is not None
    return user_id, session_token


async def _execute_queued_proposal_job(app, job_id: uuid.UUID) -> None:
    """Consome exatamente os args reais enfileirados no ARQ e executa a task com hooks reais."""
    queued = await app.state.arq_pool.queued_jobs()
    match = next((j for j in queued if j.job_id == str(job_id)), None)
    assert match is not None, f"Job {job_id} não encontrado na fila ARQ."

    worker_ctx = {
        "session_factory": app.state.session_factory,
        "lock_manager": RedisJobLockManager(app.state.redis, default_ttl_seconds=120),
        "learning_engine": FakeLearningEngineAdapter(step_delay_seconds=0.0),
        "on_initial_proposal_result": persist_initial_proposal_result,
        "on_feedback_revision_result": persist_feedback_revision_result,
    }
    if match.function == "run_initial_proposal_job":
        await run_initial_proposal_job(worker_ctx, *match.args)
    elif match.function == "run_feedback_revision_job":
        await run_feedback_revision_job(worker_ctx, *match.args)
    else:
        raise AssertionError(f"Task inesperada na fila: {match.function}")


@pytest.fixture
async def live_app_client() -> AsyncIterator[tuple[AsyncClient, object]]:
    settings = Settings(cors_origins=ALLOWED_ORIGIN, job_lock_ttl_seconds=120)
    app = create_app(settings=settings)
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            yield client, app


async def test_create_briefing_dispatches_job_and_worker_persists_structured_v1_draft(
    live_app_client: tuple[AsyncClient, object],
) -> None:
    client, app = live_app_client
    created_users: list[uuid.UUID] = []
    tokens: list[str] = []
    job_ids: list[uuid.UUID] = []
    lock_keys: list[str] = []

    try:
        user_id, token = await _register_user(client, name="Planner", prefix="brief-v1")
        created_users.append(user_id)
        tokens.append(token)

        create_res = await client.post(
            "/api/v1/briefings",
            headers={"Origin": ALLOWED_ORIGIN},
            json=_valid_briefing_payload(),
        )
        assert create_res.status_code == 202
        body = create_res.json()
        briefing_id = uuid.UUID(body["briefing"]["id"])
        job_id = uuid.UUID(body["job"]["id"])
        job_ids.append(job_id)
        lock_keys.append(build_job_lock_key(JobTargetType.BRIEFING, briefing_id))

        assert body["briefing"]["status"] == "PLANNING"
        assert body["briefing"]["parent_briefing_id"] is None
        assert body["job"]["job_type"] == "INITIAL_PROPOSAL"
        assert body["job"]["status"] == "QUEUED"

        # Listagem e detalhe retornam o briefing recém-criado
        list_res = await client.get("/api/v1/briefings")
        assert list_res.status_code == 200
        assert [b["id"] for b in list_res.json()] == [str(briefing_id)]

        detail_res = await client.get(f"/api/v1/briefings/{briefing_id}")
        assert detail_res.status_code == 200
        assert detail_res.json()["topic"] == "React + TypeScript com Vite"

        # Executa o worker real com hook de persistência
        await _execute_queued_proposal_job(app, job_id)

        # Polling reflete SUCCEEDED com result_id apontando para v1
        job_res = await client.get(f"/api/v1/jobs/{job_id}")
        assert job_res.status_code == 200
        job_body = job_res.json()
        assert job_body["status"] == "SUCCEEDED"
        assert job_body["result_id"] is not None

        # Proposta v1 disponível como DRAFT com seções tipadas, fontes e exclusões explícitas
        proposals_res = await client.get(f"/api/v1/briefings/{briefing_id}/proposals")
        assert proposals_res.status_code == 200
        proposals = proposals_res.json()
        assert len(proposals) == 1
        v1 = proposals[0]
        assert v1["id"] == job_body["result_id"]
        assert v1["version_number"] == 1
        assert v1["status"] == "DRAFT"
        assert v1["route_taken"] is None
        assert "React + TypeScript com Vite" in v1["project_summary"]
        assert len(v1["sections"]) == 2
        item_types = {
            item["item_type"]
            for sec in v1["sections"]
            for item in sec["planned_items"]
        }
        assert item_types == {"STUDY", "ACTIVITY", "MILESTONE"}
        assert len(v1["mapped_sources"]) >= 2
        assert len(v1["explicit_exclusions"]) >= 1
    finally:
        for jid in job_ids:
            await _cleanup_arq_job(app.state.arq_pool, jid)
        if lock_keys:
            await app.state.redis.delete(*lock_keys)
        for tok in tokens:
            await app.state.redis.delete(build_session_key(tok))
        for uid in created_users:
            await _cleanup_user(app.state.session_factory, uid)


async def test_incomplete_briefing_rejected_with_422_and_dispatches_no_job(
    live_app_client: tuple[AsyncClient, object],
) -> None:
    client, app = live_app_client
    created_users: list[uuid.UUID] = []
    tokens: list[str] = []

    try:
        user_id, token = await _register_user(client, name="Invalid", prefix="brief-422")
        created_users.append(user_id)
        tokens.append(token)

        # Sem topic e com practical_goal em branco
        invalid_payload = _valid_briefing_payload(practical_goal="   ")
        invalid_payload.pop("topic")
        res = await client.post(
            "/api/v1/briefings",
            headers={"Origin": ALLOWED_ORIGIN},
            json=invalid_payload,
        )
        assert res.status_code == 422
        error_fields = {err["loc"][-1] for err in res.json()["detail"]}
        assert "topic" in error_fields
        assert "practical_goal" in error_fields

        # Campo desconhecido também deve ser rejeitado (extra="forbid")
        extra_res = await client.post(
            "/api/v1/briefings",
            headers={"Origin": ALLOWED_ORIGIN},
            json=_valid_briefing_payload(unexpected_field="boom"),
        )
        assert extra_res.status_code == 422

        # Nenhum briefing criado
        list_res = await client.get("/api/v1/briefings")
        assert list_res.status_code == 200
        assert list_res.json() == []
    finally:
        for tok in tokens:
            await app.state.redis.delete(build_session_key(tok))
        for uid in created_users:
            await _cleanup_user(app.state.session_factory, uid)


async def test_feedback_loop_covers_local_targeted_deep_research_and_concurrency_guards(
    live_app_client: tuple[AsyncClient, object],
) -> None:
    client, app = live_app_client
    created_users: list[uuid.UUID] = []
    tokens: list[str] = []
    job_ids: list[uuid.UUID] = []
    lock_keys: list[str] = []

    try:
        user_id, token = await _register_user(client, name="Reviewer", prefix="brief-fb")
        created_users.append(user_id)
        tokens.append(token)

        create_res = await client.post(
            "/api/v1/briefings",
            headers={"Origin": ALLOWED_ORIGIN},
            json=_valid_briefing_payload(),
        )
        assert create_res.status_code == 202
        briefing_id = uuid.UUID(create_res.json()["briefing"]["id"])
        init_job_id = uuid.UUID(create_res.json()["job"]["id"])
        job_ids.append(init_job_id)
        lock_keys.append(build_job_lock_key(JobTargetType.BRIEFING, briefing_id))
        await _execute_queued_proposal_job(app, init_job_id)

        # Feedback em branco -> 422
        blank_res = await client.post(
            f"/api/v1/briefings/{briefing_id}/proposals/1/feedback",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"user_feedback": "   \n  "},
        )
        assert blank_res.status_code == 422

        # 1) Rota LOCAL (v1 -> REJECTED, v2 -> DRAFT)
        fb1_text = "Simplificar o resumo e ajustar a ordem das entregas"
        fb1_res = await client.post(
            f"/api/v1/briefings/{briefing_id}/proposals/1/feedback",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"user_feedback": fb1_text},
        )
        assert fb1_res.status_code == 202
        fb1_job_id = uuid.UUID(fb1_res.json()["job"]["id"])
        job_ids.append(fb1_job_id)

        # Segundo feedback concorrente enquanto o primeiro ainda detém o lock -> 409
        dup_fb = await client.post(
            f"/api/v1/briefings/{briefing_id}/proposals/1/feedback",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"user_feedback": "Outro ajuste concorrente"},
        )
        assert dup_fb.status_code == 409

        await _execute_queued_proposal_job(app, fb1_job_id)

        # 2) Rota TARGETED (v2 -> REJECTED, v3 -> DRAFT)
        fb2_text = "Incluir configuração do builder Vite no setup inicial"
        fb2_res = await client.post(
            f"/api/v1/briefings/{briefing_id}/proposals/2/feedback",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"user_feedback": fb2_text},
        )
        assert fb2_res.status_code == 202
        fb2_job_id = uuid.UUID(fb2_res.json()["job"]["id"])
        job_ids.append(fb2_job_id)
        await _execute_queued_proposal_job(app, fb2_job_id)

        # 3) Rota DEEP_RESEARCH (v3 -> REJECTED, v4 -> DRAFT)
        fb3_text = "Mudar o foco principal para outra stack e substituir fontes"
        fb3_res = await client.post(
            f"/api/v1/briefings/{briefing_id}/proposals/3/feedback",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"user_feedback": fb3_text},
        )
        assert fb3_res.status_code == 202
        fb3_job_id = uuid.UUID(fb3_res.json()["job"]["id"])
        job_ids.append(fb3_job_id)
        await _execute_queued_proposal_job(app, fb3_job_id)

        # Histórico completo v1..v4 preservado e auditável
        proposals_res = await client.get(f"/api/v1/briefings/{briefing_id}/proposals")
        assert proposals_res.status_code == 200
        versions = proposals_res.json()
        assert [v["version_number"] for v in versions] == [1, 2, 3, 4]
        assert [v["status"] for v in versions] == [
            "REJECTED",
            "REJECTED",
            "REJECTED",
            "DRAFT",
        ]
        assert versions[0]["rejection_feedback"] == fb1_text
        assert versions[1]["route_taken"] == "LOCAL"
        assert versions[1]["rejection_feedback"] == fb2_text
        assert versions[2]["route_taken"] == "TARGETED"
        assert versions[2]["rejection_feedback"] == fb3_text
        assert versions[3]["route_taken"] == "DEEP_RESEARCH"
        assert versions[3]["route_rationale"] is not None

        # Feedback em versão já REJECTED (v1) -> 409
        rejected_fb = await client.post(
            f"/api/v1/briefings/{briefing_id}/proposals/1/feedback",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"user_feedback": "Tentar revisar v1 já rejeitada"},
        )
        assert rejected_fb.status_code == 409
    finally:
        for jid in job_ids:
            await _cleanup_arq_job(app.state.arq_pool, jid)
        if lock_keys:
            await app.state.redis.delete(*lock_keys)
        for tok in tokens:
            await app.state.redis.delete(build_session_key(tok))
        for uid in created_users:
            await _cleanup_user(app.state.session_factory, uid)


async def test_approve_proposal_locks_planning_and_rejects_post_approval_changes(
    live_app_client: tuple[AsyncClient, object],
) -> None:
    client, app = live_app_client
    created_users: list[uuid.UUID] = []
    tokens: list[str] = []
    job_ids: list[uuid.UUID] = []
    lock_keys: list[str] = []

    try:
        user_id, token = await _register_user(client, name="Approver", prefix="brief-app")
        created_users.append(user_id)
        tokens.append(token)

        create_res = await client.post(
            "/api/v1/briefings",
            headers={"Origin": ALLOWED_ORIGIN},
            json=_valid_briefing_payload(),
        )
        briefing_id = uuid.UUID(create_res.json()["briefing"]["id"])
        init_job_id = uuid.UUID(create_res.json()["job"]["id"])
        job_ids.append(init_job_id)
        lock_keys.append(build_job_lock_key(JobTargetType.BRIEFING, briefing_id))
        await _execute_queued_proposal_job(app, init_job_id)

        approve_res = await client.post(
            f"/api/v1/briefings/{briefing_id}/proposals/1/approve",
            headers={"Origin": ALLOWED_ORIGIN},
        )
        assert approve_res.status_code == 202
        body = approve_res.json()
        synth_job_id = uuid.UUID(body["job"]["id"])
        job_ids.append(synth_job_id)

        assert body["briefing"]["status"] == "APPROVED"
        assert body["briefing"]["approved_at"] is not None
        assert body["proposal"]["status"] == "APPROVED"
        assert body["proposal"]["approved_at"] is not None
        assert body["job"]["job_type"] == "SYNTHESIZE_PATH"
        assert body["job"]["status"] == "QUEUED"

        # Novo feedback após aprovação -> 409 Conflict
        fb_after = await client.post(
            f"/api/v1/briefings/{briefing_id}/proposals/1/feedback",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"user_feedback": "Quero alterar depois de aprovado"},
        )
        assert fb_after.status_code == 409

        # Nova tentativa de aprovação -> 409 Conflict
        approve_again = await client.post(
            f"/api/v1/briefings/{briefing_id}/proposals/1/approve",
            headers={"Origin": ALLOWED_ORIGIN},
        )
        assert approve_again.status_code == 409
    finally:
        for jid in job_ids:
            await _cleanup_arq_job(app.state.arq_pool, jid)
        if lock_keys:
            await app.state.redis.delete(*lock_keys)
        for tok in tokens:
            await app.state.redis.delete(build_session_key(tok))
        for uid in created_users:
            await _cleanup_user(app.state.session_factory, uid)


async def test_fork_briefing_creates_independent_planning_cycle_and_preserves_original(
    live_app_client: tuple[AsyncClient, object],
) -> None:
    client, app = live_app_client
    created_users: list[uuid.UUID] = []
    tokens: list[str] = []
    job_ids: list[uuid.UUID] = []
    lock_keys: list[str] = []

    try:
        user_id, token = await _register_user(client, name="Forker", prefix="brief-fork")
        created_users.append(user_id)
        tokens.append(token)

        create_res = await client.post(
            "/api/v1/briefings",
            headers={"Origin": ALLOWED_ORIGIN},
            json=_valid_briefing_payload(),
        )
        orig_id = uuid.UUID(create_res.json()["briefing"]["id"])
        init_job_id = uuid.UUID(create_res.json()["job"]["id"])
        job_ids.append(init_job_id)
        lock_keys.append(build_job_lock_key(JobTargetType.BRIEFING, orig_id))
        await _execute_queued_proposal_job(app, init_job_id)

        approve_res = await client.post(
            f"/api/v1/briefings/{orig_id}/proposals/1/approve",
            headers={"Origin": ALLOWED_ORIGIN},
        )
        assert approve_res.status_code == 202
        job_ids.append(uuid.UUID(approve_res.json()["job"]["id"]))

        # Fork alterando project_scale e limpando explicitamente additional_notes para null
        fork_res = await client.post(
            f"/api/v1/briefings/{orig_id}/fork",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"project_scale": "MEDIUM", "additional_notes": None},
        )
        assert fork_res.status_code == 202
        fork_body = fork_res.json()
        fork_id = uuid.UUID(fork_body["briefing"]["id"])
        fork_job_id = uuid.UUID(fork_body["job"]["id"])
        job_ids.append(fork_job_id)
        lock_keys.append(build_job_lock_key(JobTargetType.BRIEFING, fork_id))

        assert fork_id != orig_id
        assert fork_body["briefing"]["parent_briefing_id"] == str(orig_id)
        assert fork_body["briefing"]["status"] == "PLANNING"
        assert fork_body["briefing"]["topic"] == "React + TypeScript com Vite"
        assert fork_body["briefing"]["project_scale"] == "MEDIUM"
        assert fork_body["briefing"]["additional_notes"] is None
        assert fork_body["job"]["job_type"] == "INITIAL_PROPOSAL"

        # Fork sem overrides (body vazio) preserva `additional_notes` do original
        fork_plain_res = await client.post(
            f"/api/v1/briefings/{orig_id}/fork",
            headers={"Origin": ALLOWED_ORIGIN},
            json={},
        )
        assert fork_plain_res.status_code == 202
        fork_plain_id = uuid.UUID(fork_plain_res.json()["briefing"]["id"])
        job_ids.append(uuid.UUID(fork_plain_res.json()["job"]["id"]))
        lock_keys.append(build_job_lock_key(JobTargetType.BRIEFING, fork_plain_id))
        assert (
            fork_plain_res.json()["briefing"]["additional_notes"]
            == "Evitar Next.js ou SSR nesta fase"
        )

        # Enviar null explícito para campo obrigatório no fork deve falhar com 422
        null_topic_res = await client.post(
            f"/api/v1/briefings/{orig_id}/fork",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"topic": None},
        )
        assert null_topic_res.status_code == 422

        # Briefing original permanece intocado (APPROVED + additional_notes preservado)
        orig_detail = await client.get(f"/api/v1/briefings/{orig_id}")
        assert orig_detail.status_code == 200
        assert orig_detail.json()["status"] == "APPROVED"
        assert orig_detail.json()["project_scale"] == "SMALL"
        assert (
            orig_detail.json()["additional_notes"]
            == "Evitar Next.js ou SSR nesta fase"
        )
    finally:
        for jid in job_ids:
            await _cleanup_arq_job(app.state.arq_pool, jid)
        if lock_keys:
            await app.state.redis.delete(*lock_keys)
        for tok in tokens:
            await app.state.redis.delete(build_session_key(tok))
        for uid in created_users:
            await _cleanup_user(app.state.session_factory, uid)


async def test_briefing_endpoints_enforce_authentication_and_user_isolation(
    live_app_client: tuple[AsyncClient, object],
) -> None:
    client, app = live_app_client
    created_users: list[uuid.UUID] = []
    tokens: list[str] = []
    job_ids: list[uuid.UUID] = []
    lock_keys: list[str] = []

    try:
        # Usuário anônimo -> 401
        assert (await client.get("/api/v1/briefings")).status_code == 401
        assert (
            await client.post(
                "/api/v1/briefings",
                headers={"Origin": ALLOWED_ORIGIN},
                json=_valid_briefing_payload(),
            )
        ).status_code == 401

        # Dono cria briefing e gera v1
        owner_id, owner_token = await _register_user(
            client, name="Owner", prefix="brief-owner"
        )
        created_users.append(owner_id)
        tokens.append(owner_token)

        create_res = await client.post(
            "/api/v1/briefings",
            headers={"Origin": ALLOWED_ORIGIN},
            json=_valid_briefing_payload(),
        )
        briefing_id = uuid.UUID(create_res.json()["briefing"]["id"])
        init_job_id = uuid.UUID(create_res.json()["job"]["id"])
        job_ids.append(init_job_id)
        lock_keys.append(build_job_lock_key(JobTargetType.BRIEFING, briefing_id))
        await _execute_queued_proposal_job(app, init_job_id)

        # Troca para outro usuário autenticado
        client.cookies.clear()
        other_id, other_token = await _register_user(
            client, name="Intruder", prefix="brief-other"
        )
        created_users.append(other_id)
        tokens.append(other_token)

        # Outro usuário não vê, não lista, não faz fork, não envia feedback e não aprova
        assert (await client.get("/api/v1/briefings")).json() == []
        assert (await client.get(f"/api/v1/briefings/{briefing_id}")).status_code == 404
        assert (
            await client.get(f"/api/v1/briefings/{briefing_id}/proposals")
        ).status_code == 404
        assert (
            await client.post(
                f"/api/v1/briefings/{briefing_id}/fork",
                headers={"Origin": ALLOWED_ORIGIN},
                json={},
            )
        ).status_code == 404
        assert (
            await client.post(
                f"/api/v1/briefings/{briefing_id}/proposals/1/feedback",
                headers={"Origin": ALLOWED_ORIGIN},
                json={"user_feedback": "Tentativa indevida"},
            )
        ).status_code == 404
        assert (
            await client.post(
                f"/api/v1/briefings/{briefing_id}/proposals/1/approve",
                headers={"Origin": ALLOWED_ORIGIN},
            )
        ).status_code == 404
    finally:
        for jid in job_ids:
            await _cleanup_arq_job(app.state.arq_pool, jid)
        if lock_keys:
            await app.state.redis.delete(*lock_keys)
        for tok in tokens:
            await app.state.redis.delete(build_session_key(tok))
        for uid in created_users:
            await _cleanup_user(app.state.session_factory, uid)
