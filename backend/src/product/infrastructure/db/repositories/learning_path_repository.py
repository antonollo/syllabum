"""Async PostgreSQL repository for `LearningPath` synthesis and eager-loaded queries."""

from __future__ import annotations

from datetime import UTC, datetime
import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from contracts import (
    ActivityItem,
    IngestedSourceResource,
    ItemType,
    MilestoneItem,
    ResourceKind,
    StudyItem,
    SynthesizedLearningPath,
)
from product.domain.learning_paths import (
    ItemProgressStatus,
    LearningPathAlreadyExistsError,
    LearningPathStatus,
)
from product.infrastructure.db.models.learning_path import (
    ItemProgress,
    ItemResource,
    LearningPath,
    PathSection,
    SectionItem,
)

_TREE_LOAD_OPTIONS = (
    selectinload(LearningPath.sections)
    .selectinload(PathSection.items)
    .selectinload(SectionItem.resources),
    selectinload(LearningPath.sections)
    .selectinload(PathSection.items)
    .selectinload(SectionItem.progress),
)


class LearningPathRepository:
    """Repositório assíncrono para persistência atômica e leitura eager-loaded de trilhas."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_from_synthesis(
        self,
        *,
        user_id: uuid.UUID,
        briefing_id: uuid.UUID,
        proposal_version_id: uuid.UUID,
        synthesized: SynthesizedLearningPath,
        learning_path_id: uuid.UUID | None = None,
    ) -> LearningPath:
        """Grava a árvore congelada da trilha e pré-cria `item_progress (TODO)` na mesma transação."""
        path_id = learning_path_id or uuid.uuid4()
        learning_path = LearningPath(
            id=path_id,
            user_id=user_id,
            briefing_id=briefing_id,
            proposal_version_id=proposal_version_id,
            title=synthesized.title,
            project_specification=synthesized.project_specification,
            status=LearningPathStatus.ACTIVE.value,
        )

        for contract_section in synthesized.sections:
            section = PathSection(
                id=uuid.uuid4(),
                order_index=contract_section.order_index,
                title=contract_section.title,
                summary=contract_section.summary,
            )
            for contract_item in contract_section.items:
                if isinstance(contract_item, StudyItem):
                    section_item = SectionItem(
                        id=uuid.uuid4(),
                        order_index=contract_item.order_index,
                        item_type=ItemType.STUDY.value,
                        title=contract_item.title,
                        conceptual_bridge=contract_item.conceptual_bridge,
                    )
                    for resource_idx, contract_resource in enumerate(
                        contract_item.resources,
                        start=1,
                    ):
                        if isinstance(contract_resource, IngestedSourceResource):
                            section_item.resources.append(
                                ItemResource(
                                    id=uuid.uuid4(),
                                    order_index=resource_idx,
                                    source_kind=ResourceKind.INGESTED_SOURCE.value,
                                    title=contract_resource.title,
                                    url=contract_resource.url,
                                    relevance_note=contract_resource.relevance_note,
                                )
                            )
                        else:
                            section_item.resources.append(
                                ItemResource(
                                    id=uuid.uuid4(),
                                    order_index=resource_idx,
                                    source_kind=ResourceKind.CURATED_REFERENCE.value,
                                    title=contract_resource.title,
                                    url=contract_resource.url,
                                    provider=contract_resource.provider,
                                    recommended_scope=contract_resource.recommended_scope,
                                    relevance_note=contract_resource.relevance_note,
                                )
                            )
                elif isinstance(contract_item, ActivityItem):
                    section_item = SectionItem(
                        id=uuid.uuid4(),
                        order_index=contract_item.order_index,
                        item_type=ItemType.ACTIVITY.value,
                        title=contract_item.title,
                        instructions=contract_item.instructions,
                        criteria=list(contract_item.verification_criteria),
                    )
                elif isinstance(contract_item, MilestoneItem):
                    section_item = SectionItem(
                        id=uuid.uuid4(),
                        order_index=contract_item.order_index,
                        item_type=ItemType.MILESTONE.value,
                        title=contract_item.title,
                        deliverable_description=contract_item.deliverable_description,
                        criteria=list(contract_item.acceptance_criteria),
                    )
                else:  # pragma: no cover - exaustivo pelo contrato discriminado
                    raise TypeError(
                        f"Unsupported section item: {type(contract_item)!r}"
                    )

                section_item.progress = ItemProgress(
                    id=uuid.uuid4(),
                    status=ItemProgressStatus.TODO.value,
                )
                section.items.append(section_item)

            learning_path.sections.append(section)

        try:
            async with self._session.begin_nested():
                self._session.add(learning_path)
                await self._session.flush()
        except IntegrityError as exc:
            sqlstate = getattr(exc.orig, "sqlstate", None)
            if sqlstate == "23505":
                raise LearningPathAlreadyExistsError(
                    briefing_id=briefing_id,
                    proposal_version_id=proposal_version_id,
                ) from exc
            raise

        loaded = await self.get_by_id(path_id)
        assert loaded is not None
        return loaded

    async def get_by_id(self, learning_path_id: uuid.UUID) -> LearningPath | None:
        """Carrega a trilha completa (seções, itens, recursos e progresso) sem filtro de usuário."""
        stmt = (
            select(LearningPath)
            .where(LearningPath.id == learning_path_id)
            .options(*_TREE_LOAD_OPTIONS)
            .execution_options(populate_existing=True)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id_for_user(
        self,
        *,
        learning_path_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> LearningPath | None:
        """Carrega a trilha completa garantindo isolamento estrito pelo `user_id` proprietário."""
        stmt = (
            select(LearningPath)
            .where(
                LearningPath.id == learning_path_id,
                LearningPath.user_id == user_id,
            )
            .options(*_TREE_LOAD_OPTIONS)
            .execution_options(populate_existing=True)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_briefing_id_for_user(
        self,
        *,
        briefing_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> LearningPath | None:
        """Busca a trilha sintetizada a partir do `briefing_id` do usuário proprietário."""
        stmt = (
            select(LearningPath)
            .where(
                LearningPath.briefing_id == briefing_id,
                LearningPath.user_id == user_id,
            )
            .options(*_TREE_LOAD_OPTIONS)
            .execution_options(populate_existing=True)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_user(
        self,
        *,
        user_id: uuid.UUID,
        briefing_id: uuid.UUID | None = None,
    ) -> list[LearningPath]:
        """Lista as trilhas do usuário da mais recente para a mais antiga (com filtro opcional por `briefing_id`)."""
        stmt = (
            select(LearningPath)
            .where(LearningPath.user_id == user_id)
            .options(*_TREE_LOAD_OPTIONS)
            .order_by(LearningPath.created_at.desc(), LearningPath.id.desc())
        )
        if briefing_id is not None:
            stmt = stmt.where(LearningPath.briefing_id == briefing_id)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def update_item_progress(
        self,
        progress: ItemProgress,
        *,
        status: ItemProgressStatus,
        notes: str | None,
        deliverable_url: str | None,
        updated_at: datetime | None = None,
    ) -> ItemProgress:
        """Atualiza exclusivamente a linha mutável `item_progress` sem tocar no snapshot estrutural."""
        now = updated_at or datetime.now(UTC)
        if status == ItemProgressStatus.DONE:
            if (
                progress.status != ItemProgressStatus.DONE.value
                or progress.completed_at is None
            ):
                progress.completed_at = now
        else:
            progress.completed_at = None

        progress.status = status.value
        progress.notes = notes
        progress.deliverable_url = deliverable_url
        progress.updated_at = now
        await self._session.flush()
        return progress

    async def update_path_status(
        self,
        learning_path: LearningPath,
        *,
        status: LearningPathStatus,
        transitioned_at: datetime | None = None,
    ) -> LearningPath:
        """Atualiza o status operacional (`COMPLETED` ou `ARCHIVED`) e o respectivo carimbo temporal."""
        now = transitioned_at or datetime.now(UTC)
        learning_path.status = status.value
        if status == LearningPathStatus.COMPLETED:
            learning_path.completed_at = learning_path.completed_at or now
        elif status == LearningPathStatus.ARCHIVED:
            learning_path.archived_at = learning_path.archived_at or now
        learning_path.updated_at = now
        await self._session.flush()
        return learning_path
