"""sprint3 configuration foundation

Revision ID: c42e01f1d7b8
Revises: 96f34a046ed2
Create Date: 2026-11-06
"""
from alembic import op
import sqlalchemy as sa


revision = "c42e01f1d7b8"
down_revision = "96f34a046ed2"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "v2_sys_dictionary",
        sa.Column("dict_type", sa.String(length=64), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("label", sa.String(length=128), nullable=False),
        sa.Column("value", sa.String(length=255)),
        sa.Column("parent_code", sa.String(length=64)),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("description", sa.String(length=255)),
        sa.Column("extra_json", sa.JSON()),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("dict_type", "code", name="uq_v2_dictionary_type_code"),
    )
    op.create_index("ix_v2_sys_dictionary_dict_type", "v2_sys_dictionary", ["dict_type"])
    op.create_index("ix_v2_sys_dictionary_status", "v2_sys_dictionary", ["status"])

    op.create_table(
        "v2_sys_parameter",
        sa.Column("key", sa.String(length=128), nullable=False),
        sa.Column("group_code", sa.String(length=64), nullable=False),
        sa.Column("label", sa.String(length=128), nullable=False),
        sa.Column("value_payload", sa.Text()),
        sa.Column("value_type", sa.String(length=16), nullable=False),
        sa.Column("encrypted", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("description", sa.String(length=255)),
        sa.Column("updated_by", sa.String(length=36)),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["updated_by"], ["v2_sys_user.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_v2_sys_parameter_key", "v2_sys_parameter", ["key"], unique=True)
    op.create_index("ix_v2_sys_parameter_group_code", "v2_sys_parameter", ["group_code"])

    op.create_table(
        "v2_sys_parameter_revision",
        sa.Column("parameter_id", sa.String(length=36), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("value_payload", sa.Text()),
        sa.Column("value_type", sa.String(length=16), nullable=False),
        sa.Column("encrypted", sa.Boolean(), nullable=False),
        sa.Column("change_note", sa.String(length=255)),
        sa.Column("changed_by", sa.String(length=36), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["changed_by"], ["v2_sys_user.id"]),
        sa.ForeignKeyConstraint(["parameter_id"], ["v2_sys_parameter.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("parameter_id", "version", name="uq_v2_parameter_revision_version"),
    )
    op.create_index(
        "ix_v2_sys_parameter_revision_parameter_id", "v2_sys_parameter_revision", ["parameter_id"]
    )


def downgrade():
    op.drop_index("ix_v2_sys_parameter_revision_parameter_id", table_name="v2_sys_parameter_revision")
    op.drop_table("v2_sys_parameter_revision")
    op.drop_index("ix_v2_sys_parameter_group_code", table_name="v2_sys_parameter")
    op.drop_index("ix_v2_sys_parameter_key", table_name="v2_sys_parameter")
    op.drop_table("v2_sys_parameter")
    op.drop_index("ix_v2_sys_dictionary_status", table_name="v2_sys_dictionary")
    op.drop_index("ix_v2_sys_dictionary_dict_type", table_name="v2_sys_dictionary")
    op.drop_table("v2_sys_dictionary")
