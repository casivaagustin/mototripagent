"""aprobación de cuentas (ADR-0023)

Revision ID: b3d1f0a92c57
Revises: 8e463ce7aa04
Create Date: 2026-12-22

"""
import sqlalchemy as sa
from alembic import op

revision = "b3d1f0a92c57"
down_revision = "8e463ce7aa04"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True))
    # las cuentas que ya existían siguen entrando; los autores del seed (password_hash "!") nunca entran
    op.execute("UPDATE users SET approved_at = created_at WHERE password_hash <> '!'")


def downgrade() -> None:
    op.drop_column("users", "approved_at")
