"""Link legacy premium users to the original promo code."""

from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()

    promo_id = connection.execute(
        sa.text("""
            SELECT id
            FROM promo_codes
            WHERE code = 'UMIDJOn'
            ORDER BY id ASC
            LIMIT 1
        """)
    ).scalar_one_or_none()

    if promo_id is not None:
        connection.execute(
            sa.text("""
                UPDATE users
                SET premium_promo_id = :promo_id
                WHERE is_premium = TRUE
                  AND premium_promo_id IS NULL
            """),
            {"promo_id": promo_id},
        )


def downgrade() -> None:
    # Data provenance is retained to avoid removing newer associations.
    pass
