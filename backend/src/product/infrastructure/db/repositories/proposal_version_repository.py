"""Async PostgreSQL repository for `ProposalVersion` persistence."""

from __future__ import annotations

from datetime import UTC, datetime
import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from contracts import FeedbackRoute, ProposalPayload
from product.domain.briefings import ProposalStateConflictError, ProposalStatus
from product.infrastructure.db.models.proposal_version import ProposalVersion


class ProposalVersionRepository:
    """Repositório assíncrono para versões de proposta (`v1..vN`) no PostgreSQL."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_version(
        self,
        *,
        briefing_id: uuid.UUID,
        version_number: int,
        payload: ProposalPayload,
        route_taken: FeedbackRoute | None = None,
        route_rationale: str | None = None,
        status: ProposalStatus = ProposalStatus.DRAFT,
        proposal_id: uuid.UUID | None = None,
    ) -> ProposalVersion:
        """Persiste uma nova versão validada da proposta, traduzindo conflitos únicos."""
        dumped = payload.model_dump(mode="json")
        proposal = ProposalVersion(
            id=proposal_id or uuid.uuid4(),
            briefing_id=briefing_id,
            version_number=version_number,
            status=status.value,
            route_taken=route_taken.value if route_taken is not None else None,
            route_rationale=route_rationale,
            project_summary=dumped["project_summary"],
            sections=dumped["sections"],
            mapped_sources=dumped["mapped_sources"],
            explicit_exclusions=dumped["explicit_exclusions"],
        )

        try:
            async with self._session.begin_nested():
                self._session.add(proposal)
                await self._session.flush()
        except IntegrityError as exc:
            orig = exc.orig
            sqlstate = getattr(orig, "sqlstate", None)
            if sqlstate == "23505":
                raise ProposalStateConflictError(
                    "Proposal version conflict: duplicate version number or active "
                    f"DRAFT/APPROVED proposal for briefing '{briefing_id}'."
                ) from exc
            raise

        return proposal

    async def get_by_id(self, proposal_id: uuid.UUID) -> ProposalVersion | None:
        """Busca uma versão de proposta pela chave primária UUID."""
        return await self._session.get(ProposalVersion, proposal_id)

    async def get_by_briefing_and_version(
        self, *, briefing_id: uuid.UUID, version_number: int
    ) -> ProposalVersion | None:
        """Busca uma versão específica (`v1..vN`) de um briefing."""
        stmt = select(ProposalVersion).where(
            ProposalVersion.briefing_id == briefing_id,
            ProposalVersion.version_number == version_number,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_current_draft(
        self, *, briefing_id: uuid.UUID
    ) -> ProposalVersion | None:
        """Retorna a proposta `DRAFT` vigente do briefing, se houver."""
        stmt = select(ProposalVersion).where(
            ProposalVersion.briefing_id == briefing_id,
            ProposalVersion.status == ProposalStatus.DRAFT.value,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_approved(self, *, briefing_id: uuid.UUID) -> ProposalVersion | None:
        """Retorna a proposta `APPROVED` do briefing, se houver."""
        stmt = select(ProposalVersion).where(
            ProposalVersion.briefing_id == briefing_id,
            ProposalVersion.status == ProposalStatus.APPROVED.value,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_latest(self, *, briefing_id: uuid.UUID) -> ProposalVersion | None:
        """Retorna a versão mais alta (`MAX(version_number)`) de um briefing."""
        stmt = (
            select(ProposalVersion)
            .where(ProposalVersion.briefing_id == briefing_id)
            .order_by(ProposalVersion.version_number.desc())
            .limit(1)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_briefing(
        self, *, briefing_id: uuid.UUID
    ) -> list[ProposalVersion]:
        """Lista todas as versões de um briefing em ordem crescente (`v1..vN`)."""
        stmt = (
            select(ProposalVersion)
            .where(ProposalVersion.briefing_id == briefing_id)
            .order_by(ProposalVersion.version_number.asc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def mark_rejected(
        self,
        proposal: ProposalVersion,
        *,
        rejection_feedback: str,
        rejected_at: datetime | None = None,
    ) -> ProposalVersion:
        """Marca uma proposta como `REJECTED` e persiste o feedback do usuário."""
        proposal.status = ProposalStatus.REJECTED.value
        proposal.rejection_feedback = rejection_feedback
        proposal.rejected_at = rejected_at or datetime.now(UTC)
        await self._session.flush()
        return proposal

    async def mark_approved(
        self,
        proposal: ProposalVersion,
        *,
        approved_at: datetime | None = None,
    ) -> ProposalVersion:
        """Marca uma proposta como `APPROVED`, traduzindo conflito do índice único parcial."""
        proposal.status = ProposalStatus.APPROVED.value
        proposal.approved_at = approved_at or datetime.now(UTC)
        try:
            async with self._session.begin_nested():
                await self._session.flush()
        except IntegrityError as exc:
            orig = exc.orig
            sqlstate = getattr(orig, "sqlstate", None)
            if sqlstate == "23505":
                raise ProposalStateConflictError(
                    f"Briefing '{proposal.briefing_id}' already has an APPROVED proposal."
                ) from exc
            raise
        return proposal
