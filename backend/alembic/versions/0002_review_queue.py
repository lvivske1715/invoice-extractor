"""review queue

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("extractions", "run_id", existing_type=sa.Integer(), nullable=True)
    op.add_column("review_items", sa.Column("note", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("review_items", "note")
    op.execute(
        "UPDATE review_items SET extraction_id = NULL "
        "WHERE extraction_id IN (SELECT id FROM extractions WHERE run_id IS NULL)"
    )
    op.execute("DELETE FROM extractions WHERE run_id IS NULL")
    op.alter_column("extractions", "run_id", existing_type=sa.Integer(), nullable=False)
