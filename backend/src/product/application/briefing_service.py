"""Application use cases for structured briefings, versioned proposals, and forks."""

from __future__ import annotations

from datetime import UTC, datetime
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from contracts import (
    BriefingInput,
    FeedbackInput,
    FeedbackRevisionOutput,
    ProposalPayload,
)
from product.domain.briefings import (
    BriefingAlreadyApprovedError,
    BriefingForkOverrides,
    BriefingNotFoundError,
    BriefingStatus,
    ProposalNotFoundError,
    ProposalStatus,
    build_forked_briefing_input,
    ensure_can_approve_proposal,
    ensure_can_submit_feedback,
    plan_feedback_revision_transition,
)
from product.domain.jobs import JobConflictError, JobTargetType, JobType
from product.infrastructure.db.models.briefing import Briefing
from product.infrastructure.db.models.job_run import JobRun
from product.infrastructure.db.models.proposal_version import ProposalVersion
from product.infrastructure.db.repositories.briefing_repository import BriefingRepository
from product.infrastructure.db.repositories.proposal_version_repository import (
    ProposalVersionRepository,
)
from product.infrastructure.jobs.dispatcher import JobDispatcher


class BriefingService:
    """Orquestra casos de uso de briefings, revisões de proposta, aprovação e *fork*."""

    def __init__(
        self,
        *,
        session: AsyncSession,
        dispatcher: JobDispatcher | None = None,
    ) -> None:
        self._session = session
        self._briefings = BriefingRepository(session)
        self._proposals = ProposalVersionRepository(session)
        self._dispatcher = dispatcher

    def _require_dispatcher(self) -> JobDispatcher:
        if self._dispatcher is None:
            raise RuntimeError(
                "JobDispatcher is required for asynchronous briefing operations."
            )
        return self._dispatcher

    async def create_briefing(
        self,
        *,
        user_id: uuid.UUID,
        briefing_input: BriefingInput,
    ) -> tuple[Briefing, JobRun]:
        """Cria um briefing em `PLANNING` e dispara assincronamente a proposta `v1`."""
        dispatcher = self._require_dispatcher()
        briefing = await self._briefings.create(
            user_id=user_id,
            briefing_input=briefing_input,
        )
        job_run = await dispatcher.dispatch(
            user_id=user_id,
            job_type=JobType.INITIAL_PROPOSAL,
            target_type=JobTargetType.BRIEFING,
            target_id=briefing.id,
            payload={
                "briefing_id": str(briefing.id),
                "briefing": briefing_input.model_dump(mode="json"),
            },
            initial_step="Na fila para geração da proposta inicial",
        )
        return briefing, job_run

    async def fork_briefing(
        self,
        *,
        user_id: uuid.UUID,
        source_briefing_id: uuid.UUID,
        overrides: BriefingForkOverrides | None = None,
    ) -> tuple[Briefing, JobRun]:
        """Deriva um novo briefing independente em `PLANNING` sem alterar a origem."""
        dispatcher = self._require_dispatcher()
        source = await self._briefings.get_by_id_for_user(
            briefing_id=source_briefing_id,
            user_id=user_id,
        )
        if source is None:
            raise BriefingNotFoundError(source_briefing_id)

        forked_input = build_forked_briefing_input(
            source.to_contract_input(),
            overrides,
        )
        forked = await self._briefings.create(
            user_id=user_id,
            briefing_input=forked_input,
            parent_briefing_id=source.id,
        )
        job_run = await dispatcher.dispatch(
            user_id=user_id,
            job_type=JobType.INITIAL_PROPOSAL,
            target_type=JobTargetType.BRIEFING,
            target_id=forked.id,
            payload={
                "briefing_id": str(forked.id),
                "briefing": forked_input.model_dump(mode="json"),
            },
            initial_step="Na fila para geração da proposta do briefing derivado",
        )
        return forked, job_run

    async def submit_feedback(
        self,
        *,
        user_id: uuid.UUID,
        briefing_id: uuid.UUID,
        version_number: int,
        user_feedback: str,
    ) -> JobRun:
        """Valida invariantes de planejamento e dispara revisão assíncrona (`vN+1`)."""
        dispatcher = self._require_dispatcher()
        briefing = await self._briefings.get_by_id_for_user(
            briefing_id=briefing_id,
            user_id=user_id,
        )
        if briefing is None:
            raise BriefingNotFoundError(briefing_id)

        proposal = await self._proposals.get_by_briefing_and_version(
            briefing_id=briefing.id,
            version_number=version_number,
        )
        if proposal is None:
            raise ProposalNotFoundError(
                briefing_id=briefing.id,
                version_number=version_number,
            )

        normalized_feedback = ensure_can_submit_feedback(
            briefing_id=briefing.id,
            briefing_status=BriefingStatus(briefing.status),
            proposal_status=ProposalStatus(proposal.status),
            user_feedback=user_feedback,
        )

        feedback_input = FeedbackInput(
            previous_proposal=proposal.to_contract_payload(),
            user_feedback=normalized_feedback,
            previous_version_number=proposal.version_number,
        )
        return await dispatcher.dispatch(
            user_id=user_id,
            job_type=JobType.FEEDBACK_REVISION,
            target_type=JobTargetType.BRIEFING,
            target_id=briefing.id,
            payload={
                "briefing_id": str(briefing.id),
                "briefing": briefing.to_contract_input().model_dump(mode="json"),
                "feedback": feedback_input.model_dump(mode="json"),
            },
            initial_step="Na fila para revisão da proposta por feedback",
        )

    async def approve_proposal(
        self,
        *,
        user_id: uuid.UUID,
        briefing_id: uuid.UUID,
        version_number: int,
    ) -> tuple[Briefing, ProposalVersion, JobRun]:
        """Congela proposta e briefing como `APPROVED` e dispara `SYNTHESIZE_PATH`."""
        dispatcher = self._require_dispatcher()
        briefing = await self._briefings.get_by_id_for_user(
            briefing_id=briefing_id,
            user_id=user_id,
        )
        if briefing is None:
            raise BriefingNotFoundError(briefing_id)

        proposal = await self._proposals.get_by_briefing_and_version(
            briefing_id=briefing.id,
            version_number=version_number,
        )
        if proposal is None:
            raise ProposalNotFoundError(
                briefing_id=briefing.id,
                version_number=version_number,
            )

        ensure_can_approve_proposal(
            briefing_id=briefing.id,
            briefing_status=BriefingStatus(briefing.status),
            proposal_status=ProposalStatus(proposal.status),
        )

        approved_at = datetime.now(UTC)
        await self._proposals.mark_approved(proposal, approved_at=approved_at)
        await self._briefings.mark_approved(briefing.id, approved_at=approved_at)

        try:
            job_run = await dispatcher.dispatch(
                user_id=user_id,
                job_type=JobType.SYNTHESIZE_PATH,
                target_type=JobTargetType.BRIEFING,
                target_id=briefing.id,
                payload={
                    "briefing_id": str(briefing.id),
                    "proposal_version_id": str(proposal.id),
                    "briefing": briefing.to_contract_input().model_dump(mode="json"),
                    "approved_proposal": proposal.to_contract_payload().model_dump(
                        mode="json"
                    ),
                },
                initial_step="Na fila para síntese da trilha de aprendizado",
            )
        except JobConflictError:
            await self._session.rollback()
            raise

        return briefing, proposal, job_run

    async def persist_initial_proposal(
        self,
        *,
        briefing_id: uuid.UUID,
        payload: ProposalPayload,
    ) -> ProposalVersion:
        """Persiste `v1` em `DRAFT` quando o worker conclui `INITIAL_PROPOSAL`."""
        briefing = await self._briefings.get_by_id(briefing_id)
        if briefing is None:
            raise BriefingNotFoundError(briefing_id)
        if BriefingStatus(briefing.status) == BriefingStatus.APPROVED:
            raise BriefingAlreadyApprovedError(briefing.id)

        proposal = await self._proposals.create_version(
            briefing_id=briefing.id,
            version_number=1,
            payload=payload,
            route_taken=None,
            route_rationale=None,
            status=ProposalStatus.DRAFT,
        )
        await self._session.commit()
        return proposal

    async def persist_feedback_revision(
        self,
        *,
        briefing_id: uuid.UUID,
        expected_version_number: int,
        user_feedback: str,
        revision: FeedbackRevisionOutput,
    ) -> ProposalVersion:
        """Transiciona `vN -> REJECTED` e grava `vN+1 (DRAFT)` na mesma transação SQL."""
        briefing = await self._briefings.get_by_id(briefing_id)
        if briefing is None:
            raise BriefingNotFoundError(briefing_id)

        current_proposal = await self._proposals.get_by_briefing_and_version(
            briefing_id=briefing.id,
            version_number=expected_version_number,
        )
        if current_proposal is None:
            raise ProposalNotFoundError(
                briefing_id=briefing.id,
                version_number=expected_version_number,
            )

        plan = plan_feedback_revision_transition(
            briefing_id=briefing.id,
            briefing_status=BriefingStatus(briefing.status),
            current_version_number=current_proposal.version_number,
            current_status=ProposalStatus(current_proposal.status),
            route_taken=revision.route_taken,
        )

        await self._proposals.mark_rejected(
            current_proposal,
            rejection_feedback=user_feedback.strip(),
        )
        new_proposal = await self._proposals.create_version(
            briefing_id=briefing.id,
            version_number=plan.next_version_number,
            payload=revision.proposal,
            route_taken=plan.route_taken,
            route_rationale=revision.route_rationale,
            status=plan.next_status,
        )
        await self._session.commit()
        return new_proposal

    async def list_briefings(self, *, user_id: uuid.UUID) -> list[Briefing]:
        """Lista todos os briefings pertencentes ao usuário autenticado."""
        return await self._briefings.list_for_user(user_id=user_id)

    async def get_briefing(
        self,
        *,
        user_id: uuid.UUID,
        briefing_id: uuid.UUID,
    ) -> Briefing:
        """Retorna um briefing validando posse estrita do usuário autenticado."""
        briefing = await self._briefings.get_by_id_for_user(
            briefing_id=briefing_id,
            user_id=user_id,
        )
        if briefing is None:
            raise BriefingNotFoundError(briefing_id)
        return briefing

    async def list_proposals(
        self,
        *,
        user_id: uuid.UUID,
        briefing_id: uuid.UUID,
    ) -> list[ProposalVersion]:
        """Lista o histórico completo de versões (`v1..vN`) de um briefing do usuário."""
        await self.get_briefing(user_id=user_id, briefing_id=briefing_id)
        return await self._proposals.list_for_briefing(briefing_id=briefing_id)
