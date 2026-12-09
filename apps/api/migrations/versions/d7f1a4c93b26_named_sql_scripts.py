"""Add a name to each project SQL record.

Revision ID: d7f1a4c93b26
Revises: c5d8e2a71f04
"""

from alembic import op
import sqlalchemy as sa


revision = "d7f1a4c93b26"
down_revision = "c5d8e2a71f04"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("v2_model_sql_version", sa.Column("title", sa.String(200), nullable=False, server_default="", comment="SQL 名称"))


def downgrade():
    op.drop_column("v2_model_sql_version", "title")
