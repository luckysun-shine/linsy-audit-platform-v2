"""Position skill applications and skill requirements.

Revision ID: f7b9c1d3e456
Revises: e6a8b0c2d345
"""

from alembic import op
import sqlalchemy as sa


revision = "f7b9c1d3e456"
down_revision = "e6a8b0c2d345"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "v2_position_skill_application",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("skill_key", sa.String(128), nullable=False),
        sa.Column("skill_name", sa.String(128), nullable=False, server_default=""),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="pending"),
        sa.Column("review_note", sa.String(1000), nullable=False, server_default=""),
        sa.Column("applicant_id", sa.String(36), sa.ForeignKey("v2_sys_user.id"), nullable=False),
        sa.Column("applicant_name", sa.String(64), nullable=False, server_default=""),
        sa.Column("reviewer_id", sa.String(36), sa.ForeignKey("v2_sys_user.id"), nullable=True),
        sa.Column("reviewer_name", sa.String(64), nullable=False, server_default=""),
        sa.UniqueConstraint("code", name="uq_v2_position_skill_application_code"),
        comment="岗位技能申请",
    )
    op.create_index("ix_v2_position_skill_application_code", "v2_position_skill_application", ["code"], unique=True)
    op.create_index("ix_v2_position_skill_application_skill_key", "v2_position_skill_application", ["skill_key"])
    op.create_index("ix_v2_position_skill_application_status", "v2_position_skill_application", ["status"])
    op.create_index("ix_v2_position_skill_application_applicant_id", "v2_position_skill_application", ["applicant_id"])
    op.create_index("ix_v2_position_skill_application_reviewer_id", "v2_position_skill_application", ["reviewer_id"])

    op.create_table(
        "v2_position_skill_requirement",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("category", sa.String(32), nullable=False, server_default="shared"),
        sa.Column("profile_key", sa.String(128), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="pending"),
        sa.Column("review_note", sa.String(1000), nullable=False, server_default=""),
        sa.Column("requester_id", sa.String(36), sa.ForeignKey("v2_sys_user.id"), nullable=False),
        sa.Column("requester_name", sa.String(64), nullable=False, server_default=""),
        sa.Column("reviewer_id", sa.String(36), sa.ForeignKey("v2_sys_user.id"), nullable=True),
        sa.Column("reviewer_name", sa.String(64), nullable=False, server_default=""),
        sa.UniqueConstraint("code", name="uq_v2_position_skill_requirement_code"),
        comment="岗位技能需求",
    )
    op.create_index("ix_v2_position_skill_requirement_code", "v2_position_skill_requirement", ["code"], unique=True)
    op.create_index("ix_v2_position_skill_requirement_category", "v2_position_skill_requirement", ["category"])
    op.create_index("ix_v2_position_skill_requirement_status", "v2_position_skill_requirement", ["status"])
    op.create_index("ix_v2_position_skill_requirement_requester_id", "v2_position_skill_requirement", ["requester_id"])
    op.create_index("ix_v2_position_skill_requirement_reviewer_id", "v2_position_skill_requirement", ["reviewer_id"])


def downgrade():
    op.drop_index("ix_v2_position_skill_requirement_reviewer_id", table_name="v2_position_skill_requirement")
    op.drop_index("ix_v2_position_skill_requirement_requester_id", table_name="v2_position_skill_requirement")
    op.drop_index("ix_v2_position_skill_requirement_status", table_name="v2_position_skill_requirement")
    op.drop_index("ix_v2_position_skill_requirement_category", table_name="v2_position_skill_requirement")
    op.drop_index("ix_v2_position_skill_requirement_code", table_name="v2_position_skill_requirement")
    op.drop_table("v2_position_skill_requirement")
    op.drop_index("ix_v2_position_skill_application_reviewer_id", table_name="v2_position_skill_application")
    op.drop_index("ix_v2_position_skill_application_applicant_id", table_name="v2_position_skill_application")
    op.drop_index("ix_v2_position_skill_application_status", table_name="v2_position_skill_application")
    op.drop_index("ix_v2_position_skill_application_skill_key", table_name="v2_position_skill_application")
    op.drop_index("ix_v2_position_skill_application_code", table_name="v2_position_skill_application")
    op.drop_table("v2_position_skill_application")
