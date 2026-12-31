"""Normalized-text hash and the 'duplicate' index status.

Revision ID: 0002_text_duplicates
Revises: 0001_initial
Create Date: 2026-12-30
"""

from pathlib import Path

from alembic import op

revision = "0002_text_duplicates"
down_revision = "0001_initial"
branch_labels = None
depends_on = None

_SQL = Path(__file__).resolve().parent.parent / "sql" / "0002_text_duplicates.sql"


def upgrade() -> None:
    op.get_bind().exec_driver_sql(_SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    raise RuntimeError("Not supported: duplicates have no index entries; restore from backup instead.")
