"""SQLAlchemy ORM models for frozen Contextual Bridge learning paths and mutable item progress."""

from __future__ import annotations

from datetime import datetime
import uuid

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from contracts import (
    ActivityItem,
    CuratedReferenceResource,
    IngestedSourceResource,
    ItemResource as ContractItemResource,
    ItemType,
    MilestoneItem,
    ResourceKind,
    StudyItem,
    SynthesizedLearningPath,
    SynthesizedSection,
    SynthesizedSectionItem,
)
from product.domain.learning_paths import ItemProgressStatus, LearningPathStatus
from product.infrastructure.db.base import Base

_LEARNING_PATH_STATUS_VALUES = ", ".join(f"'{s.value}'" for s in LearningPathStatus)
_ITEM_PROGRESS_STATUS_VALUES = ", ".join(f"'{s.value}'" for s in ItemProgressStatus)
_ITEM_TYPE_VALUES = ", ".join(f"'{t.value}'" for t in ItemType)
_RESOURCE_KIND_VALUES = ", ".join(f"'{k.value}'" for k in ResourceKind)

_SECTION_ITEM_PAYLOAD_CHECK = (
    "(item_type = 'STUDY' "
    "AND conceptual_bridge IS NOT NULL "
    "AND instructions IS NULL "
    "AND deliverable_description IS NULL "
    "AND criteria IS NULL) "
    "OR (item_type = 'ACTIVITY' "
    "AND instructions IS NOT NULL "
    "AND criteria IS NOT NULL "
    "AND (CASE WHEN jsonb_typeof(criteria) = 'array' "
    "THEN jsonb_array_length(criteria) >= 1 ELSE false END) "
    "AND conceptual_bridge IS NULL "
    "AND deliverable_description IS NULL) "
    "OR (item_type = 'MILESTONE' "
    "AND deliverable_description IS NOT NULL "
    "AND criteria IS NOT NULL "
    "AND (CASE WHEN jsonb_typeof(criteria) = 'array' "
    "THEN jsonb_array_length(criteria) >= 1 ELSE false END) "
    "AND conceptual_bridge IS NULL "
    "AND instructions IS NULL)"
)

_ITEM_RESOURCE_FIELDS_CHECK = (
    "(source_kind = 'INGESTED_SOURCE' "
    "AND url IS NOT NULL "
    "AND provider IS NULL "
    "AND recommended_scope IS NULL) "
    "OR (source_kind = 'CURATED_REFERENCE' "
    "AND provider IS NOT NULL "
    "AND recommended_scope IS NOT NULL)"
)


class LearningPath(Base):
    """Trilha de aprendizado sintetizada (estrutura congelada pós-aprovação)."""

    __tablename__ = "learning_paths"
    __table_args__ = (
        UniqueConstraint("briefing_id"),
        UniqueConstraint("proposal_version_id"),
        CheckConstraint(f"status IN ({_LEARNING_PATH_STATUS_VALUES})", name="status"),
        Index("ix_learning_paths_user_created_at", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    briefing_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("briefings.id", ondelete="CASCADE"),
        nullable=False,
    )
    proposal_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("proposal_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    project_specification: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=LearningPathStatus.ACTIVE.value,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    archived_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    sections: Mapped[list[PathSection]] = relationship(
        "PathSection",
        back_populates="learning_path",
        order_by="PathSection.order_index",
        cascade="all, delete-orphan",
    )

    def to_contract_learning_path(self) -> SynthesizedLearningPath:
        """Reconstrói e valida a árvore estrutural congelada como `SynthesizedLearningPath`."""
        contract_sections: list[SynthesizedSection] = []
        for sec in self.sections:
            contract_items: list[SynthesizedSectionItem] = []
            for item in sec.items:
                if item.item_type == ItemType.STUDY.value:
                    contract_resources: list[ContractItemResource] = []
                    for res in item.resources:
                        if res.source_kind == ResourceKind.INGESTED_SOURCE.value:
                            contract_resources.append(
                                IngestedSourceResource(
                                    title=res.title,
                                    url=res.url or "",
                                    relevance_note=res.relevance_note,
                                )
                            )
                        else:
                            contract_resources.append(
                                CuratedReferenceResource(
                                    title=res.title,
                                    provider=res.provider or "",
                                    recommended_scope=res.recommended_scope or "",
                                    relevance_note=res.relevance_note,
                                    url=res.url,
                                )
                            )
                    contract_items.append(
                        StudyItem(
                            order_index=item.order_index,
                            title=item.title,
                            conceptual_bridge=item.conceptual_bridge or "",
                            resources=tuple(contract_resources),
                        )
                    )
                elif item.item_type == ItemType.ACTIVITY.value:
                    contract_items.append(
                        ActivityItem(
                            order_index=item.order_index,
                            title=item.title,
                            instructions=item.instructions or "",
                            verification_criteria=tuple(item.criteria or ()),
                        )
                    )
                else:
                    contract_items.append(
                        MilestoneItem(
                            order_index=item.order_index,
                            title=item.title,
                            deliverable_description=item.deliverable_description or "",
                            acceptance_criteria=tuple(item.criteria or ()),
                        )
                    )

            contract_sections.append(
                SynthesizedSection(
                    order_index=sec.order_index,
                    title=sec.title,
                    summary=sec.summary,
                    items=tuple(contract_items),
                )
            )

        return SynthesizedLearningPath(
            title=self.title,
            project_specification=self.project_specification,
            sections=tuple(contract_sections),
        )


class PathSection(Base):
    """Seção ordenada imutável de uma trilha de aprendizado."""

    __tablename__ = "path_sections"
    __table_args__ = (
        UniqueConstraint(
            "learning_path_id",
            "order_index",
            name="uq_path_sections_path_order",
        ),
        CheckConstraint("order_index >= 1", name="order_index_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    learning_path_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("learning_paths.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)

    learning_path: Mapped[LearningPath] = relationship(
        "LearningPath",
        back_populates="sections",
    )
    items: Mapped[list[SectionItem]] = relationship(
        "SectionItem",
        back_populates="section",
        order_by="SectionItem.order_index",
        cascade="all, delete-orphan",
    )


class SectionItem(Base):
    """Item polimórfico ordenado (`STUDY | ACTIVITY | MILESTONE`) dentro de uma seção."""

    __tablename__ = "section_items"
    __table_args__ = (
        UniqueConstraint(
            "section_id",
            "order_index",
            name="uq_section_items_section_order",
        ),
        CheckConstraint("order_index >= 1", name="order_index_positive"),
        CheckConstraint(f"item_type IN ({_ITEM_TYPE_VALUES})", name="item_type"),
        CheckConstraint(
            _SECTION_ITEM_PAYLOAD_CHECK,
            name="payload_matches_item_type",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    section_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("path_sections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    item_type: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    conceptual_bridge: Mapped[str | None] = mapped_column(Text, nullable=True)
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    deliverable_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    criteria: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)

    section: Mapped[PathSection] = relationship(
        "PathSection",
        back_populates="items",
    )
    resources: Mapped[list[ItemResource]] = relationship(
        "ItemResource",
        back_populates="section_item",
        order_by="ItemResource.order_index",
        cascade="all, delete-orphan",
    )
    progress: Mapped[ItemProgress | None] = relationship(
        "ItemProgress",
        back_populates="section_item",
        uselist=False,
        cascade="all, delete-orphan",
    )


class ItemResource(Base):
    """Recurso normalizado (`INGESTED_SOURCE` ou `CURATED_REFERENCE`) ancorado a um item `STUDY`."""

    __tablename__ = "item_resources"
    __table_args__ = (
        UniqueConstraint(
            "section_item_id",
            "order_index",
            name="uq_item_resources_item_order",
        ),
        CheckConstraint("order_index >= 1", name="order_index_positive"),
        CheckConstraint(f"source_kind IN ({_RESOURCE_KIND_VALUES})", name="source_kind"),
        CheckConstraint(
            _ITEM_RESOURCE_FIELDS_CHECK,
            name="fields_match_source_kind",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    section_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("section_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    source_kind: Mapped[str] = mapped_column(String(30), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    url: Mapped[str | None] = mapped_column(Text, nullable=True)
    provider: Mapped[str | None] = mapped_column(Text, nullable=True)
    recommended_scope: Mapped[str | None] = mapped_column(Text, nullable=True)
    relevance_note: Mapped[str] = mapped_column(Text, nullable=False)

    section_item: Mapped[SectionItem] = relationship(
        "SectionItem",
        back_populates="resources",
    )


class ItemProgress(Base):
    """Estado mutável de execução do aluno (`1:1`), separado fisicamente da estrutura congelada."""

    __tablename__ = "item_progress"
    __table_args__ = (
        UniqueConstraint("section_item_id"),
        CheckConstraint(f"status IN ({_ITEM_PROGRESS_STATUS_VALUES})", name="status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    section_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("section_items.id", ondelete="CASCADE"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=ItemProgressStatus.TODO.value,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    deliverable_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    section_item: Mapped[SectionItem] = relationship(
        "SectionItem",
        back_populates="progress",
    )
