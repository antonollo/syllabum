"""Unit tests for briefing state-machine invariants and integration tests for `BriefingService`."""

from __future__ import annotations

from typing import Any
import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from contracts import (
    BriefingInput,
    ExplicitExclusion,
    FeedbackRevisionOutput,
    FeedbackRoute,
    ItemType,
    MappedSource,
    PlannedItem,
    PlannedSection,
    ProjectScale,
    ProposalPayload,
    ResourceKind,
)
from product.application.briefing_service import BriefingService
from product.config import get_settings
from product.domain.briefings import (
    BriefingAlreadyApprovedError,
    BriefingForkOverrides,
    BriefingNotFoundError,
    BriefingStatus,
    InvalidFeedbackError,
    ProposalRevisionPlan,
    ProposalStateConflictError,
    ProposalStatus,
    build_forked_briefing_input,
    ensure_can_approve_proposal,
    ensure_can_submit_feedback,
    plan_feedback_revision_transition,
)
from product.domain.jobs import JobConflictError, JobStatus, JobTargetType, JobType
from product.infrastructure.db.repositories.proposal_version_repository import (
    ProposalVersionRepository,
)
from product.infrastructure.db.repositories.user_repository import UserRepository
from product.infrastructure.jobs import JobDispatcher, RedisJobLockManager
from product.infrastructure.redis import close_redis_client, create_redis_client


def _sample_briefing_input(
    *,
    topic: str = "FastAPI com SQLAlchemy 2.0 Async",
    scale: ProjectScale = ProjectScale.MEDIUM,
    additional_notes: str | None = "Foco em arquitetura modular",
) -> BriefingInput:
    return BriefingInput(
        topic=topic,
        practical_goal="Construir uma API assíncrona com persistência e testes",
        prior_knowledge="Python intermediário e noções básicas de HTTP",
        stack_context="Python 3.12, FastAPI, PostgreSQL 16, Redis",
        project_scale=scale,
        additional_notes=additional_notes,
    )


def _sample_proposal_payload(summary_suffix: str = "v1") -> ProposalPayload:
    return ProposalPayload(
        project_summary=f"Projeto prático de API FastAPI Async ({summary_suffix}).",
        sections=(
            PlannedSection(
                order_index=1,
                title="Fundação Async",
                summary="Configurar engine, sessões e migrações",
                planned_items=(
                    PlannedItem(
                        order_index=1,
                        item_type=ItemType.STUDY,
                        title="Pool de conexões com AsyncEngine",
                        objective="Compreender sessões curtas e transações explícitas",
                    ),
                    PlannedItem(
                        order_index=2,
                        item_type=ItemType.ACTIVITY,
                        title="Implementar repositório assíncrono",
                        objective="Persistir entidades com AsyncSession",
                    ),
                    PlannedItem(
                        order_index=3,
                        item_type=ItemType.MILESTONE,
                        title="Suíte verde no PostgreSQL real",
                        objective="Validar constraints e rollback de testes",
                    ),
                ),
            ),
        ),
        mapped_sources=(
            MappedSource(
                title="SQLAlchemy 2.0 Async Documentation",
                source_kind=ResourceKind.INGESTED_SOURCE,
                rationale="Referência oficial de sessões assíncronas.",
                url="https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html",
            ),
        ),
        explicit_exclusions=(
            ExplicitExclusion(
                topic="Orquestração com Kubernetes",
                reason="Fora do escopo inicial de persistência assíncrona.",
            ),
        ),
    )


class _RecordingArqPool:
    """Dublê em memória de `ArqRedis` que registra os jobs enfileirados nos testes de serviço."""

    def __init__(self) -> None:
        self.enqueued: list[dict[str, Any]] = []

    async def enqueue_job(
        self,
        function: str,
        *args: Any,
        _job_id: str | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        record = {
            "function": function,
            "args": args,
            "job_id": _job_id,
            "kwargs": kwargs,
        }
        self.enqueued.append(record)
        return record


async def _create_test_user(db_session: AsyncSession, suffix: str) -> uuid.UUID:
    repo = UserRepository(db_session)
    user = await repo.create(
        name=f"User {suffix}",
        email=f"briefing-domain-{suffix}-{uuid.uuid4().hex[:8]}@example.com",
        password_hash="argon2id-test-hash",
    )
    return user.id


# ---------------------------------------------------------------------------
# Pure Domain Unit Tests (no PostgreSQL / no Redis)
# ---------------------------------------------------------------------------


def test_ensure_can_submit_feedback_normalizes_valid_draft() -> None:
    briefing_id = uuid.uuid4()
    normalized = ensure_can_submit_feedback(
        briefing_id=briefing_id,
        briefing_status=BriefingStatus.PLANNING,
        proposal_status=ProposalStatus.DRAFT,
        user_feedback="  Adicionar exemplos de índices parciais no PostgreSQL  \n",
    )
    assert normalized == "Adicionar exemplos de índices parciais no PostgreSQL"


def test_ensure_can_submit_feedback_rejects_approved_briefing() -> None:
    briefing_id = uuid.uuid4()
    with pytest.raises(BriefingAlreadyApprovedError) as exc_info:
        ensure_can_submit_feedback(
            briefing_id=briefing_id,
            briefing_status=BriefingStatus.APPROVED,
            proposal_status=ProposalStatus.APPROVED,
            user_feedback="Quero mudar o escopo",
        )
    assert exc_info.value.briefing_id == briefing_id


@pytest.mark.parametrize(
    "proposal_status",
    [ProposalStatus.REJECTED, ProposalStatus.APPROVED],
)
def test_ensure_can_submit_feedback_rejects_non_draft_proposal(
    proposal_status: ProposalStatus,
) -> None:
    with pytest.raises(ProposalStateConflictError):
        ensure_can_submit_feedback(
            briefing_id=uuid.uuid4(),
            briefing_status=BriefingStatus.PLANNING,
            proposal_status=proposal_status,
            user_feedback="Feedback sobre versão antiga",
        )


@pytest.mark.parametrize("blank_feedback", ["", "   ", "\n\t  "])
def test_ensure_can_submit_feedback_rejects_blank_feedback(
    blank_feedback: str,
) -> None:
    with pytest.raises(InvalidFeedbackError):
        ensure_can_submit_feedback(
            briefing_id=uuid.uuid4(),
            briefing_status=BriefingStatus.PLANNING,
            proposal_status=ProposalStatus.DRAFT,
            user_feedback=blank_feedback,
        )


def test_ensure_can_approve_proposal_accepts_draft_in_planning() -> None:
    ensure_can_approve_proposal(
        briefing_id=uuid.uuid4(),
        briefing_status=BriefingStatus.PLANNING,
        proposal_status=ProposalStatus.DRAFT,
    )


def test_ensure_can_approve_proposal_rejects_approved_briefing() -> None:
    briefing_id = uuid.uuid4()
    with pytest.raises(BriefingAlreadyApprovedError) as exc_info:
        ensure_can_approve_proposal(
            briefing_id=briefing_id,
            briefing_status=BriefingStatus.APPROVED,
            proposal_status=ProposalStatus.APPROVED,
        )
    assert exc_info.value.briefing_id == briefing_id


@pytest.mark.parametrize(
    "proposal_status",
    [ProposalStatus.REJECTED, ProposalStatus.APPROVED],
)
def test_ensure_can_approve_proposal_rejects_non_draft_proposal(
    proposal_status: ProposalStatus,
) -> None:
    with pytest.raises(ProposalStateConflictError):
        ensure_can_approve_proposal(
            briefing_id=uuid.uuid4(),
            briefing_status=BriefingStatus.PLANNING,
            proposal_status=proposal_status,
        )


@pytest.mark.parametrize(
    ("current_version", "route"),
    [
        (1, FeedbackRoute.LOCAL),
        (2, FeedbackRoute.TARGETED),
        (3, FeedbackRoute.DEEP_RESEARCH),
    ],
)
def test_plan_feedback_revision_transition_increments_version_and_preserves_route(
    current_version: int,
    route: FeedbackRoute,
) -> None:
    plan = plan_feedback_revision_transition(
        briefing_id=uuid.uuid4(),
        briefing_status=BriefingStatus.PLANNING,
        current_version_number=current_version,
        current_status=ProposalStatus.DRAFT,
        route_taken=route,
    )
    assert plan == ProposalRevisionPlan(
        rejected_version_number=current_version,
        next_version_number=current_version + 1,
        route_taken=route,
        next_status=ProposalStatus.DRAFT,
    )


def test_plan_feedback_revision_transition_rejects_invalid_states() -> None:
    briefing_id = uuid.uuid4()

    with pytest.raises(BriefingAlreadyApprovedError):
        plan_feedback_revision_transition(
            briefing_id=briefing_id,
            briefing_status=BriefingStatus.APPROVED,
            current_version_number=1,
            current_status=ProposalStatus.DRAFT,
            route_taken=FeedbackRoute.LOCAL,
        )

    with pytest.raises(ProposalStateConflictError):
        plan_feedback_revision_transition(
            briefing_id=briefing_id,
            briefing_status=BriefingStatus.PLANNING,
            current_version_number=1,
            current_status=ProposalStatus.REJECTED,
            route_taken=FeedbackRoute.TARGETED,
        )

    with pytest.raises(ProposalStateConflictError):
        plan_feedback_revision_transition(
            briefing_id=briefing_id,
            briefing_status=BriefingStatus.PLANNING,
            current_version_number=0,
            current_status=ProposalStatus.DRAFT,
            route_taken=FeedbackRoute.LOCAL,
        )


def test_build_forked_briefing_input_preserves_source_and_applies_overrides() -> None:
    source = _sample_briefing_input(
        topic="Docker e PostgreSQL",
        scale=ProjectScale.SMALL,
        additional_notes="Sem Kubernetes",
    )

    # Without overrides: exact clean copy
    identical = build_forked_briefing_input(source)
    assert identical == source
    assert identical is not source

    # Partial overrides + explicitly clearing additional_notes to None
    overridden = build_forked_briefing_input(
        source,
        BriefingForkOverrides(
            topic="Docker, PostgreSQL e Observabilidade",
            project_scale=ProjectScale.LARGE,
            additional_notes=None,
        ),
    )
    assert overridden.topic == "Docker, PostgreSQL e Observabilidade"
    assert overridden.project_scale == ProjectScale.LARGE
    assert overridden.additional_notes is None
    assert overridden.practical_goal == source.practical_goal
    assert overridden.prior_knowledge == source.prior_knowledge
    assert overridden.stack_context == source.stack_context

    # Source must remain untouched
    assert source.topic == "Docker e PostgreSQL"
    assert source.project_scale == ProjectScale.SMALL
    assert source.additional_notes == "Sem Kubernetes"


# ---------------------------------------------------------------------------
# Service Integration Tests (PostgreSQL via savepoint + Redis lock manager)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_briefing_service_lifecycle_create_revise_approve_and_block_post_approval(
    db_session: AsyncSession,
) -> None:
    settings = get_settings()
    redis_client = create_redis_client(settings.redis_url)
    lock_manager = RedisJobLockManager(redis_client, default_ttl_seconds=60)
    arq_pool = _RecordingArqPool()
    dispatcher = JobDispatcher(
        session=db_session,
        lock_manager=lock_manager,
        arq_pool=arq_pool,  # type: ignore[arg-type]
    )
    service = BriefingService(session=db_session, dispatcher=dispatcher)

    user_id = await _create_test_user(db_session, "lifecycle")
    briefing_id: uuid.UUID | None = None
    active_jobs: list[uuid.UUID] = []

    try:
        # 1. Create briefing -> PLANNING + INITIAL_PROPOSAL job
        briefing, initial_job = await service.create_briefing(
            user_id=user_id,
            briefing_input=_sample_briefing_input(),
        )
        briefing_id = briefing.id
        active_jobs.append(initial_job.id)
        assert briefing.status == BriefingStatus.PLANNING.value
        assert initial_job.job_type == JobType.INITIAL_PROPOSAL.value
        assert initial_job.target_type == JobTargetType.BRIEFING.value
        assert initial_job.target_id == briefing.id
        assert initial_job.status == JobStatus.QUEUED.value

        # Simulate worker completion for v1
        await lock_manager.release(
            target_type=JobTargetType.BRIEFING,
            target_id=briefing.id,
            owner_job_id=initial_job.id,
        )
        v1 = await service.persist_initial_proposal(
            briefing_id=briefing.id,
            payload=_sample_proposal_payload("v1"),
        )
        assert v1.version_number == 1
        assert v1.status == ProposalStatus.DRAFT.value

        # 2. Submit feedback -> dispatches FEEDBACK_REVISION while keeping v1 as DRAFT until worker completes
        feedback_job = await service.submit_feedback(
            user_id=user_id,
            briefing_id=briefing.id,
            version_number=1,
            user_feedback="  Incluir exemplo de índice parcial no PostgreSQL  ",
        )
        feedback_job_id = feedback_job.id
        active_jobs.append(feedback_job_id)
        assert feedback_job.job_type == JobType.FEEDBACK_REVISION.value
        assert feedback_job.target_type == JobTargetType.BRIEFING.value

        # Unified BRIEFING lock must block concurrent approval and roll back cleanly
        with pytest.raises(JobConflictError):
            await service.approve_proposal(
                user_id=user_id,
                briefing_id=briefing_id,
                version_number=1,
            )
        reloaded_briefing = await service.get_briefing(
            user_id=user_id, briefing_id=briefing_id
        )
        reloaded_v1 = await ProposalVersionRepository(
            db_session
        ).get_by_briefing_and_version(briefing_id=briefing_id, version_number=1)
        assert reloaded_briefing.status == BriefingStatus.PLANNING.value
        assert reloaded_v1 is not None
        assert reloaded_v1.status == ProposalStatus.DRAFT.value

        # Simulate worker completing feedback revision -> atomic v1 REJECTED + v2 DRAFT
        await lock_manager.release(
            target_type=JobTargetType.BRIEFING,
            target_id=briefing_id,
            owner_job_id=feedback_job_id,
        )
        v2 = await service.persist_feedback_revision(
            briefing_id=briefing.id,
            expected_version_number=1,
            user_feedback="Incluir exemplo de índice parcial no PostgreSQL",
            revision=FeedbackRevisionOutput(
                route_taken=FeedbackRoute.TARGETED,
                route_rationale="Ajuste pontual sobre índices parciais.",
                proposal=_sample_proposal_payload("v2"),
            ),
        )
        assert v2.version_number == 2
        assert v2.status == ProposalStatus.DRAFT.value
        assert v2.route_taken == FeedbackRoute.TARGETED.value

        proposals = await service.list_proposals(
            user_id=user_id, briefing_id=briefing.id
        )
        assert [(p.version_number, p.status) for p in proposals] == [
            (1, ProposalStatus.REJECTED.value),
            (2, ProposalStatus.DRAFT.value),
        ]
        assert (
            proposals[0].rejection_feedback
            == "Incluir exemplo de índice parcial no PostgreSQL"
        )

        # 3. Approve v2 -> freezes briefing + proposal and dispatches SYNTHESIZE_PATH
        approved_briefing, approved_proposal, synth_job = (
            await service.approve_proposal(
                user_id=user_id,
                briefing_id=briefing.id,
                version_number=2,
            )
        )
        active_jobs.append(synth_job.id)
        assert approved_briefing.status == BriefingStatus.APPROVED.value
        assert approved_briefing.approved_at is not None
        assert approved_proposal.status == ProposalStatus.APPROVED.value
        assert synth_job.job_type == JobType.SYNTHESIZE_PATH.value
        assert synth_job.target_type == JobTargetType.BRIEFING.value
        assert arq_pool.enqueued[-1]["args"][3]["proposal_version_id"] == str(v2.id)

        # 4. Post-approval attempts must be rejected
        await lock_manager.release(
            target_type=JobTargetType.BRIEFING,
            target_id=briefing.id,
            owner_job_id=synth_job.id,
        )
        with pytest.raises(BriefingAlreadyApprovedError):
            await service.submit_feedback(
                user_id=user_id,
                briefing_id=briefing.id,
                version_number=2,
                user_feedback="Tentar alterar após aprovação",
            )
        with pytest.raises(BriefingAlreadyApprovedError):
            await service.approve_proposal(
                user_id=user_id,
                briefing_id=briefing.id,
                version_number=2,
            )
    finally:
        if briefing_id is not None:
            for job_id in active_jobs:
                await lock_manager.release(
                    target_type=JobTargetType.BRIEFING,
                    target_id=briefing_id,
                    owner_job_id=job_id,
                )
        await close_redis_client(redis_client)


@pytest.mark.asyncio
async def test_briefing_service_fork_creates_independent_planning_cycle_and_enforces_ownership(
    db_session: AsyncSession,
) -> None:
    settings = get_settings()
    redis_client = create_redis_client(settings.redis_url)
    lock_manager = RedisJobLockManager(redis_client, default_ttl_seconds=60)
    arq_pool = _RecordingArqPool()
    dispatcher = JobDispatcher(
        session=db_session,
        lock_manager=lock_manager,
        arq_pool=arq_pool,  # type: ignore[arg-type]
    )
    service = BriefingService(session=db_session, dispatcher=dispatcher)

    owner_id = await _create_test_user(db_session, "fork-owner")
    other_id = await _create_test_user(db_session, "fork-other")
    locks_to_release: list[tuple[uuid.UUID, uuid.UUID]] = []

    try:
        original, initial_job = await service.create_briefing(
            user_id=owner_id,
            briefing_input=_sample_briefing_input(
                topic="PostgreSQL Essencial",
                scale=ProjectScale.SMALL,
                additional_notes="Foco em CRUD simples",
            ),
        )
        locks_to_release.append((original.id, initial_job.id))
        await lock_manager.release(
            target_type=JobTargetType.BRIEFING,
            target_id=original.id,
            owner_job_id=initial_job.id,
        )

        v1 = await service.persist_initial_proposal(
            briefing_id=original.id,
            payload=_sample_proposal_payload("orig-v1"),
        )
        _, _, synth_job = await service.approve_proposal(
            user_id=owner_id,
            briefing_id=original.id,
            version_number=v1.version_number,
        )
        locks_to_release.append((original.id, synth_job.id))

        # Other user cannot read or fork owner's briefing
        with pytest.raises(BriefingNotFoundError):
            await service.fork_briefing(
                user_id=other_id,
                source_briefing_id=original.id,
            )

        # Owner forks approved briefing with overrides -> independent PLANNING briefing
        forked, fork_job = await service.fork_briefing(
            user_id=owner_id,
            source_briefing_id=original.id,
            overrides=BriefingForkOverrides(
                topic="PostgreSQL Avançado e Locks",
                project_scale=ProjectScale.LARGE,
                additional_notes=None,
            ),
        )
        locks_to_release.append((forked.id, fork_job.id))

        assert forked.id != original.id
        assert forked.parent_briefing_id == original.id
        assert forked.status == BriefingStatus.PLANNING.value
        assert forked.topic == "PostgreSQL Avançado e Locks"
        assert forked.project_scale == ProjectScale.LARGE.value
        assert forked.additional_notes is None
        assert forked.practical_goal == original.practical_goal
        assert fork_job.job_type == JobType.INITIAL_PROPOSAL.value
        assert fork_job.target_id == forked.id

        # Original remains untouched in APPROVED state with its v1 proposal
        refreshed_original = await service.get_briefing(
            user_id=owner_id, briefing_id=original.id
        )
        assert refreshed_original.status == BriefingStatus.APPROVED.value
        assert refreshed_original.topic == "PostgreSQL Essencial"
        assert refreshed_original.additional_notes == "Foco em CRUD simples"
        assert len(await service.list_proposals(user_id=owner_id, briefing_id=original.id)) == 1
        assert len(await service.list_proposals(user_id=owner_id, briefing_id=forked.id)) == 0
    finally:
        for target_id, job_id in locks_to_release:
            await lock_manager.release(
                target_type=JobTargetType.BRIEFING,
                target_id=target_id,
                owner_job_id=job_id,
            )
        await close_redis_client(redis_client)
