"""Async PostgreSQL repository for `Briefing` persistence."""

from __future__ import annotations

from datetime import UTC, datetime
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from contracts import BriefingInput
from product.domain.briefings import BriefingNotFoundError, BriefingStatus
from product.infrastructure.db.models.briefing import Briefing


class BriefingRepository:
    """Repositório assíncrono para criação e consulta de `Briefing` no PostgreSQL."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        user_id: uuid.UUID,
        briefing_input: BriefingInput,
        parent_briefing_id: uuid.UUID | None = None,
        briefing_id: uuid.UUID | None = None,
    ) -> Briefing:
        """Persiste um novo briefing em estado `PLANNING` (original ou *fork*)."""
        briefing = Briefing(
            id=briefing_id or uuid.uuid4(),
            user_id=user_id,
            parent_briefing_id=parent_briefing_id,
            topic=briefing_input.topic,
            practical_goal=briefing_input.practical_goal,
            prior_knowledge=briefing_input.prior_knowledge,
            stack_context=briefing_input.stack_context,
            project_scale=briefing_input.project_scale.value,
            additional_notes=briefing_input.additional_notes,
            status=BriefingStatus.PLANNING.value,
        )
        self._session.add(briefing)
        await self._session.flush()
        return briefing

    async def get_by_id(self, briefing_id: uuid.UUID) -> Briefing | None:
        """Busca um briefing pelo UUID sem filtro de usuário (uso interno do worker)."""
        return await self._session.get(Briefing, briefing_id)

    async def get_by_id_for_user(
        self, *, briefing_id: uuid.UUID, user_id: uuid.UUID
    ) -> Briefing | None:
        """Busca um briefing garantindo isolamento estrito pelo `user_id` proprietário."""
        stmt = select(Briefing).where(
            Briefing.id == briefing_id,
            Briefing.user_id == user_id,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_user(self, *, user_id: uuid.UUID) -> list[Briefing]:
        """Lista todos os briefings de um usuário do mais recente para o mais antigo."""
        stmt = (
            select(Briefing)
            .where(Briefing.user_id == user_id)
            .order_by(Briefing.created_at.desc(), Briefing.id.desc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def mark_approved(
        self,
        briefing_id: uuid.UUID,
        *,
        approved_at: datetime | None = None,
    ) -> Briefing:
        """Marca o briefing como `APPROVED`, encerrando a fase de planejamento."""
        briefing = await self.get_by_id(briefing_id)
        if briefing is None:
            raise BriefingNotFoundError(briefing_id)
        now = approved_at or datetime.now(UTC)
        briefing.status = BriefingStatus.APPROVED.value
        briefing.approved_at = now
        briefing.updated_at = now
        await self._session.flush()
        return briefing
