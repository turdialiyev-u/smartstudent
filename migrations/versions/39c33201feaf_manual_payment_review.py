
"""Add manual payment review fields.

Revision ID: 39c33201feaf
Revises: 0006
"""

from alembic import op
import sqlalchemy as sa


revision = "39c33201feaf"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "payments",
        sa.Column("receipt_file_id", sa.String(512), nullable=True),
    )

    op.add_column(
        "payments",
        sa.Column("reviewed_by", sa.BigInteger(), nullable=True),
    )

    op.add_column(
        "payments",
        sa.Column(
            "reviewed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.add_column(
        "payments",
        sa.Column("rejection_reason", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("payments", "rejection_reason")
    op.drop_column("payments", "reviewed_at")
    op.drop_column("payments", "reviewed_by")
    op.drop_column("payments", "receipt_file_id")
