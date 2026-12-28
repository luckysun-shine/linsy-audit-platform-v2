"""Inbox read state, release UAT/signoff, clue sensitive fields.

Revision ID: e6a8b0c2d345
Revises: d5f7a9b1c234
"""

from alembic import op
import sqlalchemy as sa


revision = "e6a8b0c2d345"
down_revision = "d5f7a9b1c234"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "v2_inbox_read_state",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("v2_sys_user.id", ondelete="CASCADE"), nullable=False),
        sa.Column("item_key", sa.String(191), nullable=False),
        sa.Column("read_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("user_id", "item_key", name="uq_v2_inbox_read_user_item"),
        comment="站内待办已读状态",
    )
    op.create_index("ix_v2_inbox_read_state_user_id", "v2_inbox_read_state", ["user_id"])

    op.create_table(
        "v2_release_uat_case",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("role_name", sa.String(64), nullable=False, server_default=""),
        sa.Column("scenario", sa.String(255), nullable=False, server_default=""),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("owner", sa.String(128), nullable=False, server_default=""),
        sa.Column("evidence", sa.Text(), nullable=False),
        sa.Column("tester", sa.String(128), nullable=False, server_default=""),
        sa.Column("recorded_by", sa.String(36), sa.ForeignKey("v2_sys_user.id", ondelete="SET NULL"), nullable=True),
        comment="上线准备 UAT 用例结果",
    )
    op.create_index("ix_v2_release_uat_case_code", "v2_release_uat_case", ["code"], unique=True)

    op.create_table(
        "v2_release_signoff",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("role_code", sa.String(64), nullable=False),
        sa.Column("role_name", sa.String(128), nullable=False, server_default=""),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("signer", sa.String(128), nullable=False, server_default=""),
        sa.Column("signed_by", sa.String(36), sa.ForeignKey("v2_sys_user.id", ondelete="SET NULL"), nullable=True),
        sa.Column("signed_at", sa.DateTime(), nullable=True),
        comment="上线联合签署记录",
    )
    op.create_index("ix_v2_release_signoff_role_code", "v2_release_signoff", ["role_code"], unique=True)

    op.add_column("v2_supervision_clue", sa.Column("reporter_identity", sa.String(255), nullable=False, server_default=""))
    op.add_column("v2_supervision_clue", sa.Column("contact", sa.String(255), nullable=False, server_default=""))


def downgrade():
    op.drop_column("v2_supervision_clue", "contact")
    op.drop_column("v2_supervision_clue", "reporter_identity")
    op.drop_index("ix_v2_release_signoff_role_code", table_name="v2_release_signoff")
    op.drop_table("v2_release_signoff")
    op.drop_index("ix_v2_release_uat_case_code", table_name="v2_release_uat_case")
    op.drop_table("v2_release_uat_case")
    op.drop_index("ix_v2_inbox_read_state_user_id", table_name="v2_inbox_read_state")
    op.drop_table("v2_inbox_read_state")
