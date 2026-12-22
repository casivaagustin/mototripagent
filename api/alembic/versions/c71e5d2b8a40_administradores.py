"""administradores (ADR-0023)

Revision ID: c71e5d2b8a40
Revises: b3d1f0a92c57
Create Date: 2026-12-22

"""
import sqlalchemy as sa
from alembic import op

revision = "c71e5d2b8a40"
down_revision = "b3d1f0a92c57"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("is_admin", sa.Boolean(), server_default="false", nullable=False))


def downgrade() -> None:
    op.drop_column("users", "is_admin")
