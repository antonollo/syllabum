"""Unit and REST+ARQ integration tests covering `specs/learning-paths/spec.md`."""

from __future__ import annotations

from collections.abc import AsyncIterator
import uuid

from httpx import ASGITransport, AsyncClient
import pytest
from sqlalchemy import delete

from ai_engine import FakeLearningEngineAdapter
from contracts import ItemType
from product.config import Settings
from product.domain.jobs import JobTargetType
from product.domain.learning_paths import (
    InvalidDeliverableError,
    ItemProgressStatus,
    LearningPathStateConflictError,
    LearningPathStatus,
    SectionLockedError,
    SectionLockStatus,
    SectionProgressSnapshot,
    compute_learning_path_status_after_progress,
    compute_section_lock_statuses,
    ensure_can_archive_learning_path,
    ensure_can_update_item_progress,
)
from product.infrastructure.db.models.user import User
from product.infrastructure.db.repositories.learning_path_repository import (
    LearningPathRepository,
)
from product.infrastructure.jobs import RedisJobLockManager, build_job_lock_key
from product.infrastructure.security.sessions import build_session_key
from product.infrastructure.worker import (
    persist_initial_proposal_result,
    persist_synthesized_path_result,
    run_initial_proposal_job,
    run_synthesize_path_job,
)
from product.main import create_app

ALLOWED_ORIGIN = "http://localhost:5173"


# ---------------------------------------------------------------------------
# 1. Pure Domain Unit Tests (`product/domain/learning_paths.py`)
# ---------------------------------------------------------------------------


def test_domain_compute_section_lock_statuses_evaluates_order_and_relocks() -> None:
    assert compute_section_lock_statuses(()) == {}

    sec1_id, sec2_id, sec3_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()

    # Passa fora de ordem para garantir ordenação explícita por order_index
    initial = (
        SectionProgressSnapshot(
            section_id=sec3_id,
            order_index=3,
            item_statuses=(ItemProgressStatus.TODO,),
        ),
        SectionProgressSnapshot(
            section_id=sec1_id,
            order_index=1,
            item_statuses=(ItemProgressStatus.DONE, ItemProgressStatus.IN_PROGRESS),
        ),
        SectionProgressSnapshot(
            section_id=sec2_id,
            order_index=2,
            item_statuses=(ItemProgressStatus.TODO, ItemProgressStatus.TODO),
        ),
    )
    assert compute_section_lock_statuses(initial) == {
        sec1_id: SectionLockStatus.UNLOCKED,
        sec2_id: SectionLockStatus.LOCKED,
        sec3_id: SectionLockStatus.LOCKED,
    }

    # Concluir 100% da Seção 1 desbloqueia Seção 2, mantendo Seção 3 bloqueada
    sec1_done = (
        SectionProgressSnapshot(
            section_id=sec1_id,
            order_index=1,
            item_statuses=(ItemProgressStatus.DONE, ItemProgressStatus.DONE),
        ),
        SectionProgressSnapshot(
            section_id=sec2_id,
            order_index=2,
            item_statuses=(ItemProgressStatus.DONE, ItemProgressStatus.TODO),
        ),
        SectionProgressSnapshot(
            section_id=sec3_id,
            order_index=3,
            item_statuses=(ItemProgressStatus.TODO,),
        ),
    )
    assert compute_section_lock_statuses(sec1_done) == {
        sec1_id: SectionLockStatus.UNLOCKED,
        sec2_id: SectionLockStatus.UNLOCKED,
        sec3_id: SectionLockStatus.LOCKED,
    }

    # Reverter item da Seção 1 re-bloqueia Seções 2 e 3 mesmo que Seção 2 já estivesse DONE
    relocked = (
        SectionProgressSnapshot(
            section_id=sec1_id,
            order_index=1,
            item_statuses=(ItemProgressStatus.DONE, ItemProgressStatus.TODO),
        ),
        SectionProgressSnapshot(
            section_id=sec2_id,
            order_index=2,
            item_statuses=(ItemProgressStatus.DONE, ItemProgressStatus.DONE),
        ),
        SectionProgressSnapshot(
            section_id=sec3_id,
            order_index=3,
            item_statuses=(ItemProgressStatus.TODO,),
        ),
    )
    assert compute_section_lock_statuses(relocked) == {
        sec1_id: SectionLockStatus.UNLOCKED,
        sec2_id: SectionLockStatus.LOCKED,
        sec3_id: SectionLockStatus.LOCKED,
    }

    # Seção anterior vazia não desbloqueia seções seguintes
    empty_first = (
        SectionProgressSnapshot(
            section_id=sec1_id,
            order_index=1,
            item_statuses=(),
        ),
        SectionProgressSnapshot(
            section_id=sec2_id,
            order_index=2,
            item_statuses=(ItemProgressStatus.TODO,),
        ),
    )
    assert compute_section_lock_statuses(empty_first) == {
        sec1_id: SectionLockStatus.UNLOCKED,
        sec2_id: SectionLockStatus.LOCKED,
    }


def test_domain_ensure_can_update_item_progress_enforces_lifecycle_lock_and_deliverable() -> None:
    ensure_can_update_item_progress(
        path_status=LearningPathStatus.ACTIVE,
        section_lock_status=SectionLockStatus.UNLOCKED,
        item_type=ItemType.STUDY,
        deliverable_url=None,
    )
    ensure_can_update_item_progress(
        path_status=LearningPathStatus.ACTIVE,
        section_lock_status=SectionLockStatus.UNLOCKED,
        item_type=ItemType.ACTIVITY,
        deliverable_url="https://github.com/syllabum/lab/pull/1",
    )
    ensure_can_update_item_progress(
        path_status=LearningPathStatus.ACTIVE,
        section_lock_status=SectionLockStatus.UNLOCKED,
        item_type=ItemType.MILESTONE,
        deliverable_url="https://github.com/syllabum/lab/releases/tag/v1.0.0",
    )

    for terminal_status in (LearningPathStatus.COMPLETED, LearningPathStatus.ARCHIVED):
        with pytest.raises(LearningPathStateConflictError):
            ensure_can_update_item_progress(
                path_status=terminal_status,
                section_lock_status=SectionLockStatus.UNLOCKED,
                item_type=ItemType.ACTIVITY,
                deliverable_url=None,
            )

    with pytest.raises(SectionLockedError):
        ensure_can_update_item_progress(
            path_status=LearningPathStatus.ACTIVE,
            section_lock_status=SectionLockStatus.LOCKED,
            item_type=ItemType.STUDY,
            deliverable_url=None,
        )

    with pytest.raises(InvalidDeliverableError):
        ensure_can_update_item_progress(
            path_status=LearningPathStatus.ACTIVE,
            section_lock_status=SectionLockStatus.UNLOCKED,
            item_type=ItemType.STUDY,
            deliverable_url="https://github.com/syllabum/lab",
        )


def test_domain_compute_learning_path_status_after_progress_requires_all_items_done() -> None:
    s1, s2 = uuid.uuid4(), uuid.uuid4()

    with pytest.raises(LearningPathStateConflictError):
        compute_learning_path_status_after_progress(
            current_status=LearningPathStatus.ARCHIVED,
            sections=(),
        )
    with pytest.raises(LearningPathStateConflictError):
        compute_learning_path_status_after_progress(
            current_status=LearningPathStatus.COMPLETED,
            sections=(),
        )

    assert (
        compute_learning_path_status_after_progress(
            current_status=LearningPathStatus.ACTIVE,
            sections=(),
        )
        == LearningPathStatus.ACTIVE
    )

    partial = (
        SectionProgressSnapshot(
            section_id=s1,
            order_index=1,
            item_statuses=(ItemProgressStatus.DONE, ItemProgressStatus.DONE),
        ),
        SectionProgressSnapshot(
            section_id=s2,
            order_index=2,
            item_statuses=(ItemProgressStatus.IN_PROGRESS, ItemProgressStatus.DONE),
        ),
    )
    assert (
        compute_learning_path_status_after_progress(
            current_status=LearningPathStatus.ACTIVE,
            sections=partial,
        )
        == LearningPathStatus.ACTIVE
    )

    all_done = (
        SectionProgressSnapshot(
            section_id=s1,
            order_index=1,
            item_statuses=(ItemProgressStatus.DONE, ItemProgressStatus.DONE),
        ),
        SectionProgressSnapshot(
            section_id=s2,
            order_index=2,
            item_statuses=(ItemProgressStatus.DONE, ItemProgressStatus.DONE),
        ),
    )
    assert (
        compute_learning_path_status_after_progress(
            current_status=LearningPathStatus.ACTIVE,
            sections=all_done,
        )
        == LearningPathStatus.COMPLETED
    )


def test_domain_ensure_can_archive_learning_path_allows_only_active() -> None:
    ensure_can_archive_learning_path(current_status=LearningPathStatus.ACTIVE)

    for terminal_status in (LearningPathStatus.COMPLETED, LearningPathStatus.ARCHIVED):
        with pytest.raises(LearningPathStateConflictError):
            ensure_can_archive_learning_path(current_status=terminal_status)


# ---------------------------------------------------------------------------
# 2. REST + ARQ End-to-End Integration Tests (`specs/learning-paths/spec.md`)
# ---------------------------------------------------------------------------


def _valid_briefing_payload() -> dict[str, object]:
    return {
        "topic": "FastAPI + SQLAlchemy 2.0 Async",
        "practical_goal": "Construir workspace sequencial com snapshot imutável e progresso separado",
        "prior_knowledge": "Python intermediário, HTTP/REST e noções de SQL",
        "stack_context": "Python 3.12, FastAPI, SQLAlchemy 2.0, PostgreSQL 16, Redis 7",
        "project_scale": "SMALL",
        "additional_notes": "Priorizar prática orientada a entregáveis reais",
    }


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


async def _execute_queued_worker_job(app, job_id: uuid.UUID) -> None:
    queued = await app.state.arq_pool.queued_jobs()
    match = next((j for j in queued if j.job_id == str(job_id)), None)
    assert match is not None, f"Job {job_id} não encontrado na fila ARQ."

    worker_ctx = {
        "session_factory": app.state.session_factory,
        "lock_manager": RedisJobLockManager(app.state.redis, default_ttl_seconds=120),
        "learning_engine": FakeLearningEngineAdapter(step_delay_seconds=0.0),
        "on_initial_proposal_result": persist_initial_proposal_result,
        "on_synthesize_path_result": persist_synthesized_path_result,
    }
    if match.function == "run_initial_proposal_job":
        await run_initial_proposal_job(worker_ctx, *match.args)
    elif match.function == "run_synthesize_path_job":
        await run_synthesize_path_job(worker_ctx, *match.args)
    else:
        raise AssertionError(f"Task inesperada na fila: {match.function}")


async def _synthesize_path_end_to_end(
    client: AsyncClient,
    app,
    *,
    job_ids: list[uuid.UUID],
    lock_keys: list[str],
) -> tuple[uuid.UUID, uuid.UUID]:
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

    await _execute_queued_worker_job(app, init_job_id)

    approve_res = await client.post(
        f"/api/v1/briefings/{briefing_id}/proposals/1/approve",
        headers={"Origin": ALLOWED_ORIGIN},
    )
    assert approve_res.status_code == 202
    synth_job_id = uuid.UUID(approve_res.json()["job"]["id"])
    job_ids.append(synth_job_id)

    await _execute_queued_worker_job(app, synth_job_id)

    job_res = await client.get(f"/api/v1/jobs/{synth_job_id}")
    assert job_res.status_code == 200
    assert job_res.json()["status"] == "SUCCEEDED"
    learning_path_id = uuid.UUID(job_res.json()["result_id"])
    return briefing_id, learning_path_id


@pytest.fixture
async def live_app_client() -> AsyncIterator[tuple[AsyncClient, object]]:
    settings = Settings(cors_origins=ALLOWED_ORIGIN, job_lock_ttl_seconds=120)
    app = create_app(settings=settings)
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            yield client, app


async def test_api_synthesized_path_exposes_contextual_bridge_and_gates_locked_sections(
    live_app_client: tuple[AsyncClient, object],
) -> None:
    client, app = live_app_client
    created_users: list[uuid.UUID] = []
    tokens: list[str] = []
    job_ids: list[uuid.UUID] = []
    lock_keys: list[str] = []

    try:
        user_id, token = await _register_user(
            client,
            name="Learner One",
            prefix="lp-gating",
        )
        created_users.append(user_id)
        tokens.append(token)

        briefing_id, path_id = await _synthesize_path_end_to_end(
            client,
            app,
            job_ids=job_ids,
            lock_keys=lock_keys,
        )

        list_res = await client.get(
            "/api/v1/learning-paths",
            params={"briefing_id": str(briefing_id)},
        )
        assert list_res.status_code == 200
        summaries = list_res.json()
        assert len(summaries) == 1
        assert summaries[0]["id"] == str(path_id)
        assert summaries[0]["status"] == "ACTIVE"
        assert summaries[0]["total_sections"] == 2
        assert summaries[0]["unlocked_sections"] == 1
        assert summaries[0]["total_items"] == 6
        assert summaries[0]["completed_items"] == 0

        detail_res = await client.get(f"/api/v1/learning-paths/{path_id}")
        assert detail_res.status_code == 200
        detail = detail_res.json()
        assert detail["status"] == "ACTIVE"
        assert [s["order_index"] for s in detail["sections"]] == [1, 2]

        sec1, sec2 = detail["sections"]
        assert sec1["lock_status"] == "UNLOCKED"
        assert sec1["total_items"] == 3
        assert sec1["completed_items"] == 0
        assert [i["item_type"] for i in sec1["items"]] == [
            "STUDY",
            "ACTIVITY",
            "MILESTONE",
        ]

        # STUDY distingue INGESTED_SOURCE aberta vs CURATED_REFERENCE paga com recorte cirúrgico
        study_item, activity_item, milestone_item = sec1["items"]
        assert study_item["conceptual_bridge"]
        assert study_item["criteria"] is None
        by_kind = {r["source_kind"]: r for r in study_item["resources"]}
        assert set(by_kind) == {"INGESTED_SOURCE", "CURATED_REFERENCE"}
        assert by_kind["INGESTED_SOURCE"]["url"].startswith("https://")
        assert by_kind["INGESTED_SOURCE"]["provider"] is None
        assert by_kind["CURATED_REFERENCE"]["provider"]
        assert by_kind["CURATED_REFERENCE"]["recommended_scope"]

        assert activity_item["instructions"]
        assert len(activity_item["criteria"]) >= 1
        assert milestone_item["deliverable_description"]
        assert len(milestone_item["criteria"]) >= 1

        # Seção 2 está LOCKED: metadados de cabeçalho presentes, mas conteúdo detalhado omitido
        assert sec2["lock_status"] == "LOCKED"
        assert sec2["title"]
        assert sec2["summary"]
        assert sec2["total_items"] == 3
        assert sec2["completed_items"] == 0
        assert sec2["items"] == []

        # Tentar atualizar item da Seção 2 (obtendo o UUID direto do banco) falha com 409
        async with app.state.session_factory() as session:
            orm_path = await LearningPathRepository(session).get_by_id(path_id)
            assert orm_path is not None
            locked_item_id = orm_path.sections[1].items[0].id

        locked_patch = await client.patch(
            f"/api/v1/learning-paths/{path_id}/items/{locked_item_id}/progress",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"status": "IN_PROGRESS"},
        )
        assert locked_patch.status_code == 409
    finally:
        for jid in job_ids:
            await _cleanup_arq_job(app.state.arq_pool, jid)
        for lk in lock_keys:
            await app.state.redis.delete(lk)
        for tok in tokens:
            await app.state.redis.delete(build_session_key(tok))
        for uid in created_users:
            await _cleanup_user(app.state.session_factory, uid)


async def test_api_enforces_structural_immutability_and_input_validation(
    live_app_client: tuple[AsyncClient, object],
) -> None:
    client, app = live_app_client
    created_users: list[uuid.UUID] = []
    tokens: list[str] = []
    job_ids: list[uuid.UUID] = []
    lock_keys: list[str] = []

    try:
        user_id, token = await _register_user(
            client,
            name="Learner Immutability",
            prefix="lp-immut",
        )
        created_users.append(user_id)
        tokens.append(token)

        _, path_id = await _synthesize_path_end_to_end(
            client,
            app,
            job_ids=job_ids,
            lock_keys=lock_keys,
        )

        detail = (await client.get(f"/api/v1/learning-paths/{path_id}")).json()
        study_id = detail["sections"][0]["items"][0]["id"]
        activity_id = detail["sections"][0]["items"][1]["id"]

        # Rotas de mutação estrutural não existem / são rejeitadas
        put_path = await client.put(
            f"/api/v1/learning-paths/{path_id}",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"title": "Tentativa de edição estrutural"},
        )
        assert put_path.status_code == 405

        del_path = await client.delete(
            f"/api/v1/learning-paths/{path_id}",
            headers={"Origin": ALLOWED_ORIGIN},
        )
        assert del_path.status_code == 405

        post_sec = await client.post(
            f"/api/v1/learning-paths/{path_id}/sections",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"title": "Nova seção ilegal"},
        )
        assert post_sec.status_code == 404

        # Campos estruturais injetados no PATCH de progresso são barrados com 422 (extra="forbid")
        for forbidden_payload in (
            {"status": "DONE", "title": "Título adulterado"},
            {"status": "DONE", "conceptual_bridge": "Ponte adulterada"},
            {"status": "DONE", "criteria": ["Critério adulterado"]},
            {"status": "DONE", "resources": []},
            {"status": "DONE", "order_index": 99},
        ):
            res = await client.patch(
                f"/api/v1/learning-paths/{path_id}/items/{activity_id}/progress",
                headers={"Origin": ALLOWED_ORIGIN},
                json=forbidden_payload,
            )
            assert res.status_code == 422

        # Payloads vazios, status nulo, URL inválida ou deliverable_url em STUDY falham com 422
        for invalid_payload in (
            {},
            {"status": None},
            {"deliverable_url": "ftp://nao-http.example.com/repo"},
        ):
            res = await client.patch(
                f"/api/v1/learning-paths/{path_id}/items/{activity_id}/progress",
                headers={"Origin": ALLOWED_ORIGIN},
                json=invalid_payload,
            )
            assert res.status_code == 422

        study_deliverable = await client.patch(
            f"/api/v1/learning-paths/{path_id}/items/{study_id}/progress",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"deliverable_url": "https://github.com/syllabum/illegal-on-study"},
        )
        assert study_deliverable.status_code == 422
    finally:
        for jid in job_ids:
            await _cleanup_arq_job(app.state.arq_pool, jid)
        for lk in lock_keys:
            await app.state.redis.delete(lk)
        for tok in tokens:
            await app.state.redis.delete(build_session_key(tok))
        for uid in created_users:
            await _cleanup_user(app.state.session_factory, uid)


async def test_api_sequential_unlock_relock_partial_completion_and_terminal_completed_state(
    live_app_client: tuple[AsyncClient, object],
) -> None:
    client, app = live_app_client
    created_users: list[uuid.UUID] = []
    tokens: list[str] = []
    job_ids: list[uuid.UUID] = []
    lock_keys: list[str] = []

    try:
        user_id, token = await _register_user(
            client,
            name="Learner Lifecycle",
            prefix="lp-lifecycle",
        )
        created_users.append(user_id)
        tokens.append(token)

        _, path_id = await _synthesize_path_end_to_end(
            client,
            app,
            job_ids=job_ids,
            lock_keys=lock_keys,
        )

        async with app.state.session_factory() as session:
            orm_before = await LearningPathRepository(session).get_by_id(path_id)
            assert orm_before is not None
            frozen_contract_before = orm_before.to_contract_learning_path()

        initial = (await client.get(f"/api/v1/learning-paths/{path_id}")).json()
        s1_study, s1_activity, s1_milestone = initial["sections"][0]["items"]

        # 1) Conclui todos os 3 itens da Seção 1 -> desbloqueia automaticamente a Seção 2
        res1 = await client.patch(
            f"/api/v1/learning-paths/{path_id}/items/{s1_study['id']}/progress",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"status": "DONE", "notes": "Resumo sobre AsyncEngine anotado."},
        )
        assert res1.status_code == 200
        assert res1.json()["sections"][1]["lock_status"] == "LOCKED"

        res2 = await client.patch(
            f"/api/v1/learning-paths/{path_id}/items/{s1_activity['id']}/progress",
            headers={"Origin": ALLOWED_ORIGIN},
            json={
                "status": "DONE",
                "notes": "Savepoints testados.",
                "deliverable_url": "https://github.com/syllabum/mvp/commit/abc1234",
            },
        )
        assert res2.status_code == 200
        assert res2.json()["sections"][1]["lock_status"] == "LOCKED"

        res3 = await client.patch(
            f"/api/v1/learning-paths/{path_id}/items/{s1_milestone['id']}/progress",
            headers={"Origin": ALLOWED_ORIGIN},
            json={
                "status": "DONE",
                "deliverable_url": "https://github.com/syllabum/mvp/pull/10",
            },
        )
        assert res3.status_code == 200
        unlocked_body = res3.json()
        assert unlocked_body["status"] == "ACTIVE"
        assert unlocked_body["sections"][1]["lock_status"] == "UNLOCKED"
        assert len(unlocked_body["sections"][1]["items"]) == 3

        s2_study, s2_activity, s2_milestone = unlocked_body["sections"][1]["items"]

        # 2) Conclusão parcial: todos os MILESTONEs em DONE, mas STUDY/ACTIVITY da Seção 2 pendentes -> ACTIVE
        partial_res = await client.patch(
            f"/api/v1/learning-paths/{path_id}/items/{s2_milestone['id']}/progress",
            headers={"Origin": ALLOWED_ORIGIN},
            json={
                "status": "DONE",
                "deliverable_url": "https://github.com/syllabum/mvp/releases/tag/v0.1",
            },
        )
        assert partial_res.status_code == 200
        assert partial_res.json()["status"] == "ACTIVE"
        assert partial_res.json()["completed_at"] is None
        assert partial_res.json()["completed_items"] == 4

        # 3) Reverter item da Seção 1 para IN_PROGRESS (sem enviar notes/deliverable_url) preserva campos e re-bloqueia Seção 2
        revert_res = await client.patch(
            f"/api/v1/learning-paths/{path_id}/items/{s1_activity['id']}/progress",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"status": "IN_PROGRESS"},
        )
        assert revert_res.status_code == 200
        reverted_body = revert_res.json()
        reverted_activity = reverted_body["sections"][0]["items"][1]
        assert reverted_activity["progress"]["status"] == "IN_PROGRESS"
        assert reverted_activity["progress"]["completed_at"] is None
        assert reverted_activity["progress"]["notes"] == "Savepoints testados."
        assert (
            reverted_activity["progress"]["deliverable_url"]
            == "https://github.com/syllabum/mvp/commit/abc1234"
        )
        assert reverted_body["sections"][1]["lock_status"] == "LOCKED"
        assert reverted_body["sections"][1]["items"] == []

        # Consulta GET e tentativa de PATCH na Seção 2 respeitam o re-bloqueio
        get_relocked = (await client.get(f"/api/v1/learning-paths/{path_id}")).json()
        assert get_relocked["sections"][1]["lock_status"] == "LOCKED"
        assert get_relocked["sections"][1]["items"] == []

        patch_while_relocked = await client.patch(
            f"/api/v1/learning-paths/{path_id}/items/{s2_study['id']}/progress",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"status": "DONE"},
        )
        assert patch_while_relocked.status_code == 409

        # 4) Re-conclui item da Seção 1 e conclui os itens restantes da Seção 2 -> trilha vira COMPLETED
        recomplete_s1 = await client.patch(
            f"/api/v1/learning-paths/{path_id}/items/{s1_activity['id']}/progress",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"status": "DONE"},
        )
        assert recomplete_s1.status_code == 200
        assert recomplete_s1.json()["sections"][1]["lock_status"] == "UNLOCKED"
        # O progresso gravado anteriormente no MILESTONE da Seção 2 permanece intacto
        assert (
            recomplete_s1.json()["sections"][1]["items"][2]["progress"]["status"]
            == "DONE"
        )

        await client.patch(
            f"/api/v1/learning-paths/{path_id}/items/{s2_study['id']}/progress",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"status": "DONE"},
        )
        final_res = await client.patch(
            f"/api/v1/learning-paths/{path_id}/items/{s2_activity['id']}/progress",
            headers={"Origin": ALLOWED_ORIGIN},
            json={
                "status": "DONE",
                "deliverable_url": "https://github.com/syllabum/mvp/pull/11",
            },
        )
        assert final_res.status_code == 200
        completed_body = final_res.json()
        assert completed_body["status"] == "COMPLETED"
        assert completed_body["completed_at"] is not None
        assert completed_body["completed_items"] == 6
        assert completed_body["total_items"] == 6

        # 5) Snapshot estrutural congelado no PostgreSQL permanece 100% idêntico ao original
        async with app.state.session_factory() as session:
            orm_after = await LearningPathRepository(session).get_by_id(path_id)
            assert orm_after is not None
            assert orm_after.to_contract_learning_path() == frozen_contract_before

        # 6) Em COMPLETED (v1), leitura segue completa, mas novas mutações ou archive retornam 409
        read_completed = await client.get(f"/api/v1/learning-paths/{path_id}")
        assert read_completed.status_code == 200
        assert read_completed.json()["status"] == "COMPLETED"
        assert len(read_completed.json()["sections"][1]["items"]) == 3

        mutate_completed = await client.patch(
            f"/api/v1/learning-paths/{path_id}/items/{s1_study['id']}/progress",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"status": "IN_PROGRESS"},
        )
        assert mutate_completed.status_code == 409

        archive_completed = await client.post(
            f"/api/v1/learning-paths/{path_id}/archive",
            headers={"Origin": ALLOWED_ORIGIN},
        )
        assert archive_completed.status_code == 409
    finally:
        for jid in job_ids:
            await _cleanup_arq_job(app.state.arq_pool, jid)
        for lk in lock_keys:
            await app.state.redis.delete(lk)
        for tok in tokens:
            await app.state.redis.delete(build_session_key(tok))
        for uid in created_users:
            await _cleanup_user(app.state.session_factory, uid)


async def test_api_archive_active_path_and_strict_auth_ownership_isolation(
    live_app_client: tuple[AsyncClient, object],
) -> None:
    client, app = live_app_client
    created_users: list[uuid.UUID] = []
    tokens: list[str] = []
    job_ids: list[uuid.UUID] = []
    lock_keys: list[str] = []

    try:
        # Chamada sem cookie de sessão retorna 401
        unauth_res = await client.get("/api/v1/learning-paths")
        assert unauth_res.status_code == 401

        owner_id, owner_token = await _register_user(
            client,
            name="Owner Learner",
            prefix="lp-owner",
        )
        created_users.append(owner_id)
        tokens.append(owner_token)

        _, path_id = await _synthesize_path_end_to_end(
            client,
            app,
            job_ids=job_ids,
            lock_keys=lock_keys,
        )
        owner_detail = (await client.get(f"/api/v1/learning-paths/{path_id}")).json()
        first_item_id = owner_detail["sections"][0]["items"][0]["id"]

        # Usuário intruso em cliente isolado recebe lista vazia e 404 em todas as operações
        transport = ASGITransport(app=app)
        async with AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as intruder_client:
            intruder_id, intruder_token = await _register_user(
                intruder_client,
                name="Intruder Learner",
                prefix="lp-intruder",
            )
            created_users.append(intruder_id)
            tokens.append(intruder_token)

            assert (await intruder_client.get("/api/v1/learning-paths")).json() == []
            assert (
                await intruder_client.get(f"/api/v1/learning-paths/{path_id}")
            ).status_code == 404
            assert (
                await intruder_client.patch(
                    f"/api/v1/learning-paths/{path_id}/items/{first_item_id}/progress",
                    headers={"Origin": ALLOWED_ORIGIN},
                    json={"status": "DONE"},
                )
            ).status_code == 404
            assert (
                await intruder_client.post(
                    f"/api/v1/learning-paths/{path_id}/archive",
                    headers={"Origin": ALLOWED_ORIGIN},
                )
            ).status_code == 404

        # Proprietário registra progresso parcial e arquiva a trilha ACTIVE
        progress_res = await client.patch(
            f"/api/v1/learning-paths/{path_id}/items/{first_item_id}/progress",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"status": "IN_PROGRESS", "notes": "Pausado antes de criar fork."},
        )
        assert progress_res.status_code == 200

        unknown_item_res = await client.patch(
            f"/api/v1/learning-paths/{path_id}/items/{uuid.uuid4()}/progress",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"status": "DONE"},
        )
        assert unknown_item_res.status_code == 404

        archive_res = await client.post(
            f"/api/v1/learning-paths/{path_id}/archive",
            headers={"Origin": ALLOWED_ORIGIN},
        )
        assert archive_res.status_code == 200
        archived_body = archive_res.json()
        assert archived_body["status"] == "ARCHIVED"
        assert archived_body["archived_at"] is not None

        # Trilha ARCHIVED bloqueia novas atualizações de progresso e segundo archive com 409
        mutate_archived = await client.patch(
            f"/api/v1/learning-paths/{path_id}/items/{first_item_id}/progress",
            headers={"Origin": ALLOWED_ORIGIN},
            json={"status": "DONE"},
        )
        assert mutate_archived.status_code == 409

        rearchive = await client.post(
            f"/api/v1/learning-paths/{path_id}/archive",
            headers={"Origin": ALLOWED_ORIGIN},
        )
        assert rearchive.status_code == 409

        # Consulta histórica segue disponível com as notas preservadas
        historical_get = await client.get(f"/api/v1/learning-paths/{path_id}")
        assert historical_get.status_code == 200
        assert historical_get.json()["status"] == "ARCHIVED"
        assert (
            historical_get.json()["sections"][0]["items"][0]["progress"]["notes"]
            == "Pausado antes de criar fork."
        )
    finally:
        for jid in job_ids:
            await _cleanup_arq_job(app.state.arq_pool, jid)
        for lk in lock_keys:
            await app.state.redis.delete(lk)
        for tok in tokens:
            await app.state.redis.delete(build_session_key(tok))
        for uid in created_users:
            await _cleanup_user(app.state.session_factory, uid)
