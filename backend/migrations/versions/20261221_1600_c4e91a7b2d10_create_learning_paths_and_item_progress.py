"""create_learning_paths_and_item_progress

Revision ID: c4e91a7b2d10
Revises: 98dcdd203ed1
Create Date: 2026-12-21 16:00:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "c4e91a7b2d10"
down_revision: Union[str, Sequence[str], None] = "98dcdd203ed1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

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


def upgrade() -> None:
    op.create_table(
        "learning_paths",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("briefing_id", sa.UUID(), nullable=False),
        sa.Column("proposal_version_id", sa.UUID(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("project_specification", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'COMPLETED', 'ARCHIVED')",
            name=op.f("ck_learning_paths_status"),
        ),
        sa.ForeignKeyConstraint(
            ["briefing_id"],
            ["briefings.id"],
            name=op.f("fk_learning_paths_briefing_id_briefings"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["proposal_version_id"],
            ["proposal_versions.id"],
            name=op.f("fk_learning_paths_proposal_version_id_proposal_versions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_learning_paths_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_learning_paths")),
        sa.UniqueConstraint(
            "briefing_id",
            name=op.f("uq_learning_paths_briefing_id"),
        ),
        sa.UniqueConstraint(
            "proposal_version_id",
            name=op.f("uq_learning_paths_proposal_version_id"),
        ),
    )
    op.create_index(
        "ix_learning_paths_user_created_at",
        "learning_paths",
        ["user_id", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_learning_paths_user_id"),
        "learning_paths",
        ["user_id"],
        unique=False,
    )

    op.create_table(
        "path_sections",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("learning_path_id", sa.UUID(), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "order_index >= 1",
            name=op.f("ck_path_sections_order_index_positive"),
        ),
        sa.ForeignKeyConstraint(
            ["learning_path_id"],
            ["learning_paths.id"],
            name=op.f("fk_path_sections_learning_path_id_learning_paths"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_path_sections")),
        sa.UniqueConstraint(
            "learning_path_id",
            "order_index",
            name="uq_path_sections_path_order",
        ),
    )
    op.create_index(
        op.f("ix_path_sections_learning_path_id"),
        "path_sections",
        ["learning_path_id"],
        unique=False,
    )

    op.create_table(
        "section_items",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("section_id", sa.UUID(), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False),
        sa.Column("item_type", sa.String(length=20), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("conceptual_bridge", sa.Text(), nullable=True),
        sa.Column("instructions", sa.Text(), nullable=True),
        sa.Column("deliverable_description", sa.Text(), nullable=True),
        sa.Column("criteria", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.CheckConstraint(
            "item_type IN ('STUDY', 'ACTIVITY', 'MILESTONE')",
            name=op.f("ck_section_items_item_type"),
        ),
        sa.CheckConstraint(
            "order_index >= 1",
            name=op.f("ck_section_items_order_index_positive"),
        ),
        sa.CheckConstraint(
            _SECTION_ITEM_PAYLOAD_CHECK,
            name=op.f("ck_section_items_payload_matches_item_type"),
        ),
        sa.ForeignKeyConstraint(
            ["section_id"],
            ["path_sections.id"],
            name=op.f("fk_section_items_section_id_path_sections"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_section_items")),
        sa.UniqueConstraint(
            "section_id",
            "order_index",
            name="uq_section_items_section_order",
        ),
    )
    op.create_index(
        op.f("ix_section_items_section_id"),
        "section_items",
        ["section_id"],
        unique=False,
    )

    op.create_table(
        "item_resources",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("section_item_id", sa.UUID(), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False),
        sa.Column("source_kind", sa.String(length=30), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("url", sa.Text(), nullable=True),
        sa.Column("provider", sa.Text(), nullable=True),
        sa.Column("recommended_scope", sa.Text(), nullable=True),
        sa.Column("relevance_note", sa.Text(), nullable=False),
        sa.CheckConstraint(
            _ITEM_RESOURCE_FIELDS_CHECK,
            name=op.f("ck_item_resources_fields_match_source_kind"),
        ),
        sa.CheckConstraint(
            "order_index >= 1",
            name=op.f("ck_item_resources_order_index_positive"),
        ),
        sa.CheckConstraint(
            "source_kind IN ('INGESTED_SOURCE', 'CURATED_REFERENCE')",
            name=op.f("ck_item_resources_source_kind"),
        ),
        sa.ForeignKeyConstraint(
            ["section_item_id"],
            ["section_items.id"],
            name=op.f("fk_item_resources_section_item_id_section_items"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_item_resources")),
        sa.UniqueConstraint(
            "section_item_id",
            "order_index",
            name="uq_item_resources_item_order",
        ),
    )
    op.create_index(
        op.f("ix_item_resources_section_item_id"),
        "item_resources",
        ["section_item_id"],
        unique=False,
    )

    op.create_table(
        "item_progress",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("section_item_id", sa.UUID(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("deliverable_url", sa.Text(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('TODO', 'IN_PROGRESS', 'DONE')",
            name=op.f("ck_item_progress_status"),
        ),
        sa.ForeignKeyConstraint(
            ["section_item_id"],
            ["section_items.id"],
            name=op.f("fk_item_progress_section_item_id_section_items"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_item_progress")),
        sa.UniqueConstraint(
            "section_item_id",
            name=op.f("uq_item_progress_section_item_id"),
        ),
    )


def downgrade() -> None:
    op.drop_table("item_progress")
    op.drop_index(
        op.f("ix_item_resources_section_item_id"),
        table_name="item_resources",
    )
    op.drop_table("item_resources")
    op.drop_index(
        op.f("ix_section_items_section_id"),
        table_name="section_items",
    )
    op.drop_table("section_items")
    op.drop_index(
        op.f("ix_path_sections_learning_path_id"),
        table_name="path_sections",
    )
    op.drop_table("path_sections")
    op.drop_index(
        op.f("ix_learning_paths_user_id"),
        table_name="learning_paths",
    )
    op.drop_index(
        "ix_learning_paths_user_created_at",
        table_name="learning_paths",
    )
    op.drop_table("learning_paths")
