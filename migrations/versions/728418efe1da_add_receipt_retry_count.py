"""add receipt retry count

Revision ID: 728418efe1da
Revises: 5349e31eb013
"""
from alembic import op
import sqlalchemy as sa


revision = '728418efe1da'
down_revision = '5349e31eb013'
branch_labels = None
depends_on = None



def upgrade() -> None:
    op.add_column(
        "payments",
        sa.Column(
            "receipt_retry_count",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column(
        "payments",
        "receipt_retry_count",
    )

