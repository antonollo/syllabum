"""PostgreSQL integration tests for `Briefing`, `ProposalVersion`, constraints, and repositories."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from contracts import (
    BriefingInput,
    ExplicitExclusion,
    FeedbackRoute,
    ItemType,
    MappedSource,
    PlannedItem,
    PlannedSection,
    ProjectScale,
    ProposalPayload,
    ResourceKind,
)
from product.domain.briefings import (
    BriefingStatus,
    ProposalStateConflictError,
    ProposalStatus,
)
from product.infrastructure.db.models.briefing import Briefing
from product.infrastructure.db.models.proposal_version import ProposalVersion
from product.infrastructure.db.repositories.briefing_repository import BriefingRepository
from product.infrastructure.db.repositories.proposal_version_repository import (
    ProposalVersionRepository,
)
from product.infrastructure.db.repositories.user_repository import UserRepository


async def _create_test_user(db_session: AsyncSession, suffix: str) -> uuid.UUID:
    repo = UserRepository(db_session)
    user = await repo.create(
        name=f"User {suffix}",
        email=f"briefing-test-{suffix}-{uuid.uuid4().hex[:8]}@example.com",
        password_hash="argon2id-test-hash",
    )
    return user.id


def _sample_briefing_input(
    *,
    topic: str = "FastAPI com SQLAlchemy 2.0 Async",
    scale: ProjectScale = ProjectScale.MEDIUM,
) -> BriefingInput:
    return BriefingInput(
        topic=topic,
        practical_goal="Construir uma API de tarefas com persistência async e testes",
        prior_knowledge="Python intermediário e noções básicas de HTTP",
        stack_context="Python 3.12, FastAPI, PostgreSQL 16, uv",
        project_scale=scale,
        additional_notes="Foco em clareza arquitetural",
    )


def _sample_proposal_payload(summary_suffix: str = "v1") -> ProposalPayload:
    return ProposalPayload(
        project_summary=f"Projeto prático de API FastAPI Async ({summary_suffix}).",
        sections=(
            PlannedSection(
                order_index=1,
                title="Fundação Async e Conexão",
                summary="Configurar engine, sessões e migrações",
                planned_items=(
                    PlannedItem(
                        order_index=1,
                        item_type=ItemType.STUDY,
                        title="Pool de conexões com AsyncEngine",
                        objective="Entender sessões curtas e expire_on_commit=False",
                    ),
                    PlannedItem(
                        order_index=2,
                        item_type=ItemType.ACTIVITY,
                        title="Criar modelo e migração inicial",
                        objective="Validar schema no PostgreSQL via Alembic",
                    ),
                    PlannedItem(
                        order_index=3,
                        item_type=ItemType.MILESTONE,
                        title="Endpoint /health conectado ao banco",
                        objective="Entregar API rodando com SELECT 1 verificado",
                    ),
                ),
            ),
        ),
        mapped_sources=(
            MappedSource(
                title="SQLAlchemy 2.0 Async Documentation",
                source_kind=ResourceKind.INGESTED_SOURCE,
                rationale="Referência oficial para AsyncSession e pool.",
                url="https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html",
            ),
            MappedSource(
                title="Curso FastAPI Avançado (Seção 4)",
                source_kind=ResourceKind.CURATED_REFERENCE,
                rationale="Exemplos práticos de injeção de dependência.",
                url=None,
            ),
        ),
        explicit_exclusions=(
            ExplicitExclusion(
                topic="Microsserviços com Kafka",
                reason="Fora do objetivo de consolidar persistência em monólito modular.",
            ),
        ),
    )


@pytest.mark.asyncio
async def test_briefing_creation_isolation_fork_and_set_null_on_parent_delete(
    db_session: AsyncSession,
) -> None:
    owner_id = await _create_test_user(db_session, "owner")
    other_id = await _create_test_user(db_session, "other")
    repo = BriefingRepository(db_session)

    original = await repo.create(
        user_id=owner_id,
        briefing_input=_sample_briefing_input(topic="Docker e PostgreSQL"),
    )
    assert original.status == BriefingStatus.PLANNING.value
    assert original.parent_briefing_id is None
    assert original.approved_at is None
    assert original.to_contract_input().topic == "Docker e PostgreSQL"

    # Strict user isolation
    assert (
        await repo.get_by_id_for_user(briefing_id=original.id, user_id=owner_id)
        is not None
    )
    assert (
        await repo.get_by_id_for_user(briefing_id=original.id, user_id=other_id)
        is None
    )

    # Fork pointing to original briefing
    forked = await repo.create(
        user_id=owner_id,
        briefing_input=_sample_briefing_input(
            topic="Docker, PostgreSQL e Redis", scale=ProjectScale.LARGE
        ),
        parent_briefing_id=original.id,
    )
    assert forked.parent_briefing_id == original.id
    assert len(await repo.list_for_user(user_id=owner_id)) == 2

    # Deleting parent must keep fork alive with parent_briefing_id = NULL (ON DELETE SET NULL)
    await db_session.execute(delete(Briefing).where(Briefing.id == original.id))
    await db_session.flush()
    await db_session.refresh(forked)
    assert forked.parent_briefing_id is None


@pytest.mark.asyncio
async def test_briefing_constraints_reject_self_fork_and_invalid_enums(
    db_session: AsyncSession,
) -> None:
    user_id = await _create_test_user(db_session, "constraints")
    self_id = uuid.uuid4()

    # Self-fork (id == parent_briefing_id) rejected by CHECK constraint
    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            db_session.add(
                Briefing(
                    id=self_id,
                    user_id=user_id,
                    parent_briefing_id=self_id,
                    topic="Auto-fork inválido",
                    practical_goal="Objetivo",
                    prior_knowledge="Base",
                    stack_context="Python",
                    project_scale=ProjectScale.SMALL.value,
                    status=BriefingStatus.PLANNING.value,
                )
            )
            await db_session.flush()

    # Invalid project_scale rejected by CHECK constraint
    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            db_session.add(
                Briefing(
                    user_id=user_id,
                    topic="Escala inválida",
                    practical_goal="Objetivo",
                    prior_knowledge="Base",
                    stack_context="Python",
                    project_scale="GIANT",
                    status=BriefingStatus.PLANNING.value,
                )
            )
            await db_session.flush()

    # Invalid briefing status rejected by CHECK constraint
    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            db_session.add(
                Briefing(
                    user_id=user_id,
                    topic="Status inválido",
                    practical_goal="Objetivo",
                    prior_knowledge="Base",
                    stack_context="Python",
                    project_scale=ProjectScale.SMALL.value,
                    status="ARCHIVED",
                )
            )
            await db_session.flush()


@pytest.mark.asyncio
async def test_proposal_versions_roundtrip_history_and_partial_unique_indexes(
    db_session: AsyncSession,
) -> None:
    user_id = await _create_test_user(db_session, "proposals")
    briefing_repo = BriefingRepository(db_session)
    proposal_repo = ProposalVersionRepository(db_session)

    briefing = await briefing_repo.create(
        user_id=user_id,
        briefing_input=_sample_briefing_input(),
    )

    payload_v1 = _sample_proposal_payload("v1")
    v1 = await proposal_repo.create_version(
        briefing_id=briefing.id,
        version_number=1,
        payload=payload_v1,
    )
    assert v1.status == ProposalStatus.DRAFT.value
    assert v1.route_taken is None
    assert v1.to_contract_payload() == payload_v1

    # Partial unique index must block a second concurrent DRAFT on the same briefing
    with pytest.raises(ProposalStateConflictError):
        await proposal_repo.create_version(
            briefing_id=briefing.id,
            version_number=2,
            payload=_sample_proposal_payload("v2-conflict"),
            route_taken=FeedbackRoute.LOCAL,
            route_rationale="Ajuste local",
        )

    # Rejecting v1 frees the DRAFT slot for v2
    await proposal_repo.mark_rejected(
        v1, rejection_feedback="Trocar exemplo de banco por PostgreSQL com JSONB"
    )
    assert v1.status == ProposalStatus.REJECTED.value
    assert v1.rejected_at is not None

    # Duplicate version_number must still be rejected by UNIQUE(briefing_id, version_number)
    with pytest.raises(ProposalStateConflictError):
        await proposal_repo.create_version(
            briefing_id=briefing.id,
            version_number=1,
            payload=_sample_proposal_payload("v1-dup"),
        )

    # Multiple REJECTED versions are allowed; create v2 (DRAFT), reject it, then create v3 (DRAFT)
    v2 = await proposal_repo.create_version(
        briefing_id=briefing.id,
        version_number=2,
        payload=_sample_proposal_payload("v2"),
        route_taken=FeedbackRoute.TARGETED,
        route_rationale="Busca pontual sobre índices parciais no PostgreSQL",
    )
    await proposal_repo.mark_rejected(
        v2, rejection_feedback="Incluir também revisão profunda de transações"
    )

    v3 = await proposal_repo.create_version(
        briefing_id=briefing.id,
        version_number=3,
        payload=_sample_proposal_payload("v3"),
        route_taken=FeedbackRoute.DEEP_RESEARCH,
        route_rationale="Mudança substancial no foco de transações distribuídas",
    )
    assert (await proposal_repo.get_current_draft(briefing_id=briefing.id)).id == v3.id
    assert [p.version_number for p in await proposal_repo.list_for_briefing(briefing_id=briefing.id)] == [
        1,
        2,
        3,
    ]

    # Approve v3 and verify partial unique index blocks a second APPROVED version
    await proposal_repo.mark_approved(v3)
    assert (await proposal_repo.get_approved(briefing_id=briefing.id)).id == v3.id

    with pytest.raises(ProposalStateConflictError):
        await proposal_repo.mark_approved(v2)


@pytest.mark.asyncio
async def test_proposal_check_constraints_enforce_route_and_version_invariants(
    db_session: AsyncSession,
) -> None:
    user_id = await _create_test_user(db_session, "proposal-checks")
    briefing = await BriefingRepository(db_session).create(
        user_id=user_id,
        briefing_input=_sample_briefing_input(),
    )
    dumped = _sample_proposal_payload("check").model_dump(mode="json")

    # v1 MUST NOT have route_taken
    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            db_session.add(
                ProposalVersion(
                    briefing_id=briefing.id,
                    version_number=1,
                    status=ProposalStatus.DRAFT.value,
                    route_taken=FeedbackRoute.LOCAL.value,
                    project_summary=dumped["project_summary"],
                    sections=dumped["sections"],
                    mapped_sources=dumped["mapped_sources"],
                    explicit_exclusions=dumped["explicit_exclusions"],
                )
            )
            await db_session.flush()

    # v2+ MUST have route_taken
    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            db_session.add(
                ProposalVersion(
                    briefing_id=briefing.id,
                    version_number=2,
                    status=ProposalStatus.DRAFT.value,
                    route_taken=None,
                    project_summary=dumped["project_summary"],
                    sections=dumped["sections"],
                    mapped_sources=dumped["mapped_sources"],
                    explicit_exclusions=dumped["explicit_exclusions"],
                )
            )
            await db_session.flush()

    # version_number must be >= 1
    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            db_session.add(
                ProposalVersion(
                    briefing_id=briefing.id,
                    version_number=0,
                    status=ProposalStatus.DRAFT.value,
                    route_taken=None,
                    project_summary=dumped["project_summary"],
                    sections=dumped["sections"],
                    mapped_sources=dumped["mapped_sources"],
                    explicit_exclusions=dumped["explicit_exclusions"],
                )
            )
            await db_session.flush()

    # Invalid route_taken rejected
    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            db_session.add(
                ProposalVersion(
                    briefing_id=briefing.id,
                    version_number=2,
                    status=ProposalStatus.DRAFT.value,
                    route_taken="MAGIC_ROUTE",
                    project_summary=dumped["project_summary"],
                    sections=dumped["sections"],
                    mapped_sources=dumped["mapped_sources"],
                    explicit_exclusions=dumped["explicit_exclusions"],
                )
            )
            await db_session.flush()
