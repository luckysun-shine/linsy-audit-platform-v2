"""position risk versioning

Revision ID: a73b902ce514
Revises: c42e01f1d7b8
Create Date: 2026-11-06
"""
from alembic import op
import sqlalchemy as sa


revision = "a73b902ce514"
down_revision = "c42e01f1d7b8"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "v2_risk_position_version",
        sa.Column("version_code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.String(length=500)),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("source_version_id", sa.String(length=36)),
        sa.Column("created_by", sa.String(length=36), nullable=False),
        sa.Column("published_by", sa.String(length=36)),
        sa.Column("published_at", sa.DateTime()),
        sa.Column("publish_note", sa.String(length=500)),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]),
        sa.ForeignKeyConstraint(["published_by"], ["v2_sys_user.id"]),
        sa.ForeignKeyConstraint(["source_version_id"], ["v2_risk_position_version.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_v2_risk_position_version_status", "v2_risk_position_version", ["status"])
    op.create_index(
        "ix_v2_risk_position_version_version_code", "v2_risk_position_version", ["version_code"], unique=True
    )
    op.create_table(
        "v2_risk_position_dimension",
        sa.Column("version_id", sa.String(length=36), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("description", sa.String(length=255)),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["version_id"], ["v2_risk_position_version.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("version_id", "code", name="uq_v2_position_dimension_code"),
    )
    op.create_index(
        "ix_v2_risk_position_dimension_version_id", "v2_risk_position_dimension", ["version_id"]
    )
    op.create_table(
        "v2_risk_position_rule",
        sa.Column("version_id", sa.String(length=36), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.String(length=500)),
        sa.Column("dimension_codes", sa.JSON(), nullable=False),
        sa.Column("high_count", sa.Integer(), nullable=False),
        sa.Column("high_medium_count", sa.Integer(), nullable=False),
        sa.Column("medium_count", sa.Integer(), nullable=False),
        sa.Column("medium_medium_count", sa.Integer(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["version_id"], ["v2_risk_position_version.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("version_id", "code", name="uq_v2_position_rule_code"),
    )
    op.create_index("ix_v2_risk_position_rule_version_id", "v2_risk_position_rule", ["version_id"])


def downgrade():
    op.drop_index("ix_v2_risk_position_rule_version_id", table_name="v2_risk_position_rule")
    op.drop_table("v2_risk_position_rule")
    op.drop_index("ix_v2_risk_position_dimension_version_id", table_name="v2_risk_position_dimension")
    op.drop_table("v2_risk_position_dimension")
    op.drop_index("ix_v2_risk_position_version_version_code", table_name="v2_risk_position_version")
    op.drop_index("ix_v2_risk_position_version_status", table_name="v2_risk_position_version")
    op.drop_table("v2_risk_position_version")
