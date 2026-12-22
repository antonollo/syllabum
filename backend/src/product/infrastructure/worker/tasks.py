"""ARQ background task entrypoints decoupled from concrete AI engines via `LearningEnginePort`."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any
import uuid

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts import (
    BriefingInput,
    FeedbackInput,
    FeedbackRevisionOutput,
    LearningEnginePort,
    ProposalPayload,
    StepReporter,
    SynthesizedLearningPath,
)
from product.domain.jobs import JobTargetType
from product.infrastructure.jobs.locks import RedisJobLockManager
from product.infrastructure.worker.lifecycle import execute_job_with_lifecycle


@dataclass(frozen=True, slots=True)
class JobResultContext:
    """Contexto passado aos hooks de persistência de resultado ao final de um job."""

    job_id: uuid.UUID
    target_type: JobTargetType
    target_id: uuid.UUID
    payload: dict[str, Any]
    session_factory: async_sessionmaker[AsyncSession]


ResultPersistHook = Callable[[JobResultContext, Any], Awaitable[uuid.UUID | None]]


def _extract_worker_dependencies(
    ctx: dict[str, Any],
) -> tuple[
    async_sessionmaker[AsyncSession],
    RedisJobLockManager,
    LearningEnginePort,
]:
    session_factory: async_sessionmaker[AsyncSession] = ctx["session_factory"]
    lock_manager: RedisJobLockManager = ctx["lock_manager"]
    learning_engine: LearningEnginePort = ctx["learning_engine"]
    return session_factory, lock_manager, learning_engine


def _resolve_placeholder_result_id(payload: dict[str, Any]) -> uuid.UUID:
    raw = payload.get("result_id")
    if isinstance(raw, str) and raw:
        return uuid.UUID(raw)
    return uuid.uuid4()


async def run_initial_proposal_job(
    ctx: dict[str, Any],
    job_id: str,
    target_type: str,
    target_id: str,
    payload: dict[str, Any],
) -> str:
    """Task ARQ: gera a proposta inicial (`v1`) via `LearningEnginePort`."""
    session_factory, lock_manager, learning_engine = _extract_worker_dependencies(ctx)
    parsed_job_id = uuid.UUID(job_id)
    parsed_target_type = JobTargetType(target_type)
    parsed_target_id = uuid.UUID(target_id)
    briefing = BriefingInput.model_validate(payload["briefing"])
    on_result: ResultPersistHook | None = ctx.get("on_initial_proposal_result")
    result_ctx = JobResultContext(
        job_id=parsed_job_id,
        target_type=parsed_target_type,
        target_id=parsed_target_id,
        payload=payload,
        session_factory=session_factory,
    )

    async def _work(report_step: StepReporter) -> uuid.UUID | None:
        proposal: ProposalPayload = await learning_engine.generate_initial_proposal(
            briefing,
            on_step=report_step,
        )
        if on_result is not None:
            return await on_result(result_ctx, proposal)
        return _resolve_placeholder_result_id(payload)

    job_run = await execute_job_with_lifecycle(
        job_id=parsed_job_id,
        target_type=parsed_target_type,
        target_id=parsed_target_id,
        session_factory=session_factory,
        lock_manager=lock_manager,
        work=_work,
        initial_running_step="Iniciando geração da proposta inicial",
        success_step="Proposta inicial concluída",
    )
    return str(job_run.id)


async def run_feedback_revision_job(
    ctx: dict[str, Any],
    job_id: str,
    target_type: str,
    target_id: str,
    payload: dict[str, Any],
) -> str:
    """Task ARQ: revisa a proposta atual com feedback (`LOCAL | TARGETED | DEEP_RESEARCH`)."""
    session_factory, lock_manager, learning_engine = _extract_worker_dependencies(ctx)
    parsed_job_id = uuid.UUID(job_id)
    parsed_target_type = JobTargetType(target_type)
    parsed_target_id = uuid.UUID(target_id)
    briefing = BriefingInput.model_validate(payload["briefing"])
    feedback = FeedbackInput.model_validate(payload["feedback"])
    on_result: ResultPersistHook | None = ctx.get("on_feedback_revision_result")
    result_ctx = JobResultContext(
        job_id=parsed_job_id,
        target_type=parsed_target_type,
        target_id=parsed_target_id,
        payload=payload,
        session_factory=session_factory,
    )

    async def _work(report_step: StepReporter) -> uuid.UUID | None:
        revision: FeedbackRevisionOutput = (
            await learning_engine.revise_proposal_with_feedback(
                briefing,
                feedback,
                on_step=report_step,
            )
        )
        if on_result is not None:
            return await on_result(result_ctx, revision)
        return _resolve_placeholder_result_id(payload)

    job_run = await execute_job_with_lifecycle(
        job_id=parsed_job_id,
        target_type=parsed_target_type,
        target_id=parsed_target_id,
        session_factory=session_factory,
        lock_manager=lock_manager,
        work=_work,
        initial_running_step="Iniciando revisão da proposta por feedback",
        success_step="Revisão da proposta concluída",
    )
    return str(job_run.id)


async def run_synthesize_path_job(
    ctx: dict[str, Any],
    job_id: str,
    target_type: str,
    target_id: str,
    payload: dict[str, Any],
) -> str:
    """Task ARQ: sintetiza a trilha congelada Contextual Bridge a partir da proposta aprovada."""
    session_factory, lock_manager, learning_engine = _extract_worker_dependencies(ctx)
    parsed_job_id = uuid.UUID(job_id)
    parsed_target_type = JobTargetType(target_type)
    parsed_target_id = uuid.UUID(target_id)
    briefing = BriefingInput.model_validate(payload["briefing"])
    approved_proposal = ProposalPayload.model_validate(payload["approved_proposal"])
    on_result: ResultPersistHook | None = ctx.get("on_synthesize_path_result")
    result_ctx = JobResultContext(
        job_id=parsed_job_id,
        target_type=parsed_target_type,
        target_id=parsed_target_id,
        payload=payload,
        session_factory=session_factory,
    )

    async def _work(report_step: StepReporter) -> uuid.UUID | None:
        learning_path: SynthesizedLearningPath = (
            await learning_engine.synthesize_learning_path(
                briefing,
                approved_proposal,
                on_step=report_step,
            )
        )
        if on_result is not None:
            return await on_result(result_ctx, learning_path)
        return _resolve_placeholder_result_id(payload)

    job_run = await execute_job_with_lifecycle(
        job_id=parsed_job_id,
        target_type=parsed_target_type,
        target_id=parsed_target_id,
        session_factory=session_factory,
        lock_manager=lock_manager,
        work=_work,
        initial_running_step="Iniciando síntese da trilha de aprendizado",
        success_step="Trilha de aprendizado sintetizada",
    )
    return str(job_run.id)
