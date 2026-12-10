"""Revoke premium linked to inactive promo codes."""

from alembic import op
import sqlalchemy as sa

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()

    connection.execute(
        sa.text("""
            UPDATE users
            SET is_premium = FALSE,
                premium_promo_id = NULL
            WHERE is_premium = TRUE
              AND premium_promo_id IN (
                  SELECT id
                  FROM promo_codes
                  WHERE is_active = FALSE
              )
        """)
    )


def downgrade() -> None:
    pass
