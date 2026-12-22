"""Application use cases for querying, executing, and archiving Contextual Bridge learning paths."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from contracts import ItemType, ResourceKind
from product.domain.learning_paths import (
    UNSET,
    ItemProgressOverrides,
    ItemProgressStatus,
    LearningPathNotFoundError,
    LearningPathStatus,
    SectionItemNotFoundError,
    SectionLockStatus,
    SectionProgressSnapshot,
    compute_learning_path_status_after_progress,
    compute_section_lock_statuses,
    ensure_can_archive_learning_path,
    ensure_can_update_item_progress,
)
from product.infrastructure.db.models.learning_path import (
    ItemProgress,
    LearningPath,
    PathSection,
    SectionItem,
)
from product.infrastructure.db.repositories.learning_path_repository import (
    LearningPathRepository,
)


@dataclass(frozen=True, slots=True)
class ItemResourceView:
    """Projeção de leitura de um recurso vinculado a um item `STUDY`."""

    id: uuid.UUID
    order_index: int
    source_kind: ResourceKind
    title: str
    url: str | None
    provider: str | None
    recommended_scope: str | None
    relevance_note: str


@dataclass(frozen=True, slots=True)
class ItemProgressView:
    """Projeção de leitura do progresso mutável de execução de um item."""

    status: ItemProgressStatus
    notes: str | None
    deliverable_url: str | None
    completed_at: datetime | None
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class SectionItemView:
    """Projeção de leitura de um item ordenado (`STUDY`, `ACTIVITY` ou `MILESTONE`)."""

    id: uuid.UUID
    order_index: int
    item_type: ItemType
    title: str
    conceptual_bridge: str | None
    instructions: str | None
    deliverable_description: str | None
    criteria: list[str] | None
    resources: tuple[ItemResourceView, ...]
    progress: ItemProgressView


@dataclass(frozen=True, slots=True)
class PathSectionView:
    """Projeção de leitura de uma seção com bloqueio sequencial server-side aplicado."""

    id: uuid.UUID
    order_index: int
    title: str
    summary: str
    lock_status: SectionLockStatus
    total_items: int
    completed_items: int
    items: tuple[SectionItemView, ...]


@dataclass(frozen=True, slots=True)
class LearningPathSummaryView:
    """Resumo de trilha para listagens e cards de navegação."""

    id: uuid.UUID
    briefing_id: uuid.UUID
    proposal_version_id: uuid.UUID
    title: str
    project_specification: str
    status: LearningPathStatus
    total_sections: int
    unlocked_sections: int
    total_items: int
    completed_items: int
    completed_at: datetime | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class LearningPathDetailView:
    """Árvore completa da trilha com conteúdo omitido em seções `LOCKED`."""

    id: uuid.UUID
    briefing_id: uuid.UUID
    proposal_version_id: uuid.UUID
    title: str
    project_specification: str
    status: LearningPathStatus
    total_items: int
    completed_items: int
    completed_at: datetime | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime
    sections: tuple[PathSectionView, ...]


class LearningPathService:
    """Orquestra leitura com gating sequencial, progresso item a item e arquivamento."""

    def __init__(self, *, session: AsyncSession) -> None:
        self._session = session
        self._paths = LearningPathRepository(session)

    async def list_learning_paths(
        self,
        *,
        user_id: uuid.UUID,
        briefing_id: uuid.UUID | None = None,
    ) -> list[LearningPathSummaryView]:
        """Lista trilhas pertencentes ao usuário autenticado (opcionalmente filtradas por `briefing_id`)."""
        paths = await self._paths.list_for_user(
            user_id=user_id,
            briefing_id=briefing_id,
        )
        return [self._build_summary_view(path) for path in paths]

    async def get_learning_path(
        self,
        *,
        user_id: uuid.UUID,
        learning_path_id: uuid.UUID,
    ) -> LearningPathDetailView:
        """Retorna uma trilha do usuário aplicando o bloqueio sequencial de seções."""
        learning_path = await self._require_owned_path(
            user_id=user_id,
            learning_path_id=learning_path_id,
        )
        return self._build_detail_view(learning_path)

    async def update_item_progress(
        self,
        *,
        user_id: uuid.UUID,
        learning_path_id: uuid.UUID,
        item_id: uuid.UUID,
        overrides: ItemProgressOverrides,
    ) -> LearningPathDetailView:
        """Atualiza `item_progress` de um item em seção `UNLOCKED` e reavalia conclusão da trilha."""
        learning_path = await self._require_owned_path(
            user_id=user_id,
            learning_path_id=learning_path_id,
        )
        target_section, target_item = self._find_section_and_item(
            learning_path=learning_path,
            item_id=item_id,
        )
        progress = self._require_item_progress(target_item)

        pre_snapshots = self._build_section_snapshots(learning_path)
        lock_map = compute_section_lock_statuses(pre_snapshots)
        section_lock_status = lock_map[target_section.id]

        next_status = (
            overrides.status
            if overrides.status is not UNSET
            else ItemProgressStatus(progress.status)
        )
        next_notes = (
            overrides.notes if overrides.notes is not UNSET else progress.notes
        )
        next_deliverable_url = (
            overrides.deliverable_url
            if overrides.deliverable_url is not UNSET
            else progress.deliverable_url
        )

        current_path_status = LearningPathStatus(learning_path.status)
        ensure_can_update_item_progress(
            path_status=current_path_status,
            section_lock_status=section_lock_status,
            item_type=ItemType(target_item.item_type),
            deliverable_url=next_deliverable_url,
        )

        now = datetime.now(UTC)
        await self._paths.update_item_progress(
            progress,
            status=next_status,
            notes=next_notes,
            deliverable_url=next_deliverable_url,
            updated_at=now,
        )

        post_snapshots = self._build_section_snapshots(learning_path)
        next_path_status = compute_learning_path_status_after_progress(
            current_status=current_path_status,
            sections=post_snapshots,
        )
        if next_path_status != current_path_status:
            await self._paths.update_path_status(
                learning_path,
                status=next_path_status,
                transitioned_at=now,
            )

        await self._session.commit()
        return self._build_detail_view(learning_path)

    async def archive_learning_path(
        self,
        *,
        user_id: uuid.UUID,
        learning_path_id: uuid.UUID,
    ) -> LearningPathDetailView:
        """Arquiva uma trilha `ACTIVE`, congelando mutações futuras de progresso."""
        learning_path = await self._require_owned_path(
            user_id=user_id,
            learning_path_id=learning_path_id,
        )
        ensure_can_archive_learning_path(
            current_status=LearningPathStatus(learning_path.status),
        )
        await self._paths.update_path_status(
            learning_path,
            status=LearningPathStatus.ARCHIVED,
        )
        await self._session.commit()
        return self._build_detail_view(learning_path)

    async def _require_owned_path(
        self,
        *,
        user_id: uuid.UUID,
        learning_path_id: uuid.UUID,
    ) -> LearningPath:
        learning_path = await self._paths.get_by_id_for_user(
            learning_path_id=learning_path_id,
            user_id=user_id,
        )
        if learning_path is None:
            raise LearningPathNotFoundError(learning_path_id)
        return learning_path

    @staticmethod
    def _find_section_and_item(
        *,
        learning_path: LearningPath,
        item_id: uuid.UUID,
    ) -> tuple[PathSection, SectionItem]:
        for section in learning_path.sections:
            for item in section.items:
                if item.id == item_id:
                    return section, item
        raise SectionItemNotFoundError(
            learning_path_id=learning_path.id,
            section_item_id=item_id,
        )

    @staticmethod
    def _require_item_progress(item: SectionItem) -> ItemProgress:
        if item.progress is None:  # pragma: no cover - invariante 1:1 criada na síntese
            raise RuntimeError(
                f"SectionItem '{item.id}' is missing its 1:1 ItemProgress row."
            )
        return item.progress

    @classmethod
    def _build_section_snapshots(
        cls,
        learning_path: LearningPath,
    ) -> tuple[SectionProgressSnapshot, ...]:
        return tuple(
            SectionProgressSnapshot(
                section_id=section.id,
                order_index=section.order_index,
                item_statuses=tuple(
                    ItemProgressStatus(cls._require_item_progress(item).status)
                    for item in section.items
                ),
            )
            for section in learning_path.sections
        )

    def _build_summary_view(
        self,
        learning_path: LearningPath,
    ) -> LearningPathSummaryView:
        snapshots = self._build_section_snapshots(learning_path)
        lock_map = compute_section_lock_statuses(snapshots)
        total_items = sum(len(snap.item_statuses) for snap in snapshots)
        completed_items = sum(
            1
            for snap in snapshots
            for status in snap.item_statuses
            if status == ItemProgressStatus.DONE
        )
        unlocked_sections = sum(
            1
            for lock_status in lock_map.values()
            if lock_status == SectionLockStatus.UNLOCKED
        )
        return LearningPathSummaryView(
            id=learning_path.id,
            briefing_id=learning_path.briefing_id,
            proposal_version_id=learning_path.proposal_version_id,
            title=learning_path.title,
            project_specification=learning_path.project_specification,
            status=LearningPathStatus(learning_path.status),
            total_sections=len(learning_path.sections),
            unlocked_sections=unlocked_sections,
            total_items=total_items,
            completed_items=completed_items,
            completed_at=learning_path.completed_at,
            archived_at=learning_path.archived_at,
            created_at=learning_path.created_at,
            updated_at=learning_path.updated_at,
        )

    def _build_detail_view(
        self,
        learning_path: LearningPath,
    ) -> LearningPathDetailView:
        snapshots = self._build_section_snapshots(learning_path)
        lock_map = compute_section_lock_statuses(snapshots)

        section_views: list[PathSectionView] = []
        total_items = 0
        completed_items = 0

        for section in learning_path.sections:
            section_lock = lock_map[section.id]
            sec_total = len(section.items)
            sec_completed = sum(
                1
                for item in section.items
                if ItemProgressStatus(self._require_item_progress(item).status)
                == ItemProgressStatus.DONE
            )
            total_items += sec_total
            completed_items += sec_completed

            if section_lock == SectionLockStatus.LOCKED:
                visible_items: tuple[SectionItemView, ...] = ()
            else:
                visible_items = tuple(
                    self._build_item_view(item) for item in section.items
                )

            section_views.append(
                PathSectionView(
                    id=section.id,
                    order_index=section.order_index,
                    title=section.title,
                    summary=section.summary,
                    lock_status=section_lock,
                    total_items=sec_total,
                    completed_items=sec_completed,
                    items=visible_items,
                )
            )

        return LearningPathDetailView(
            id=learning_path.id,
            briefing_id=learning_path.briefing_id,
            proposal_version_id=learning_path.proposal_version_id,
            title=learning_path.title,
            project_specification=learning_path.project_specification,
            status=LearningPathStatus(learning_path.status),
            total_items=total_items,
            completed_items=completed_items,
            completed_at=learning_path.completed_at,
            archived_at=learning_path.archived_at,
            created_at=learning_path.created_at,
            updated_at=learning_path.updated_at,
            sections=tuple(section_views),
        )

    @classmethod
    def _build_item_view(cls, item: SectionItem) -> SectionItemView:
        progress = cls._require_item_progress(item)
        return SectionItemView(
            id=item.id,
            order_index=item.order_index,
            item_type=ItemType(item.item_type),
            title=item.title,
            conceptual_bridge=item.conceptual_bridge,
            instructions=item.instructions,
            deliverable_description=item.deliverable_description,
            criteria=list(item.criteria) if item.criteria is not None else None,
            resources=tuple(
                ItemResourceView(
                    id=res.id,
                    order_index=res.order_index,
                    source_kind=ResourceKind(res.source_kind),
                    title=res.title,
                    url=res.url,
                    provider=res.provider,
                    recommended_scope=res.recommended_scope,
                    relevance_note=res.relevance_note,
                )
                for res in item.resources
            ),
            progress=ItemProgressView(
                status=ItemProgressStatus(progress.status),
                notes=progress.notes,
                deliverable_url=progress.deliverable_url,
                completed_at=progress.completed_at,
                updated_at=progress.updated_at,
            ),
        )
