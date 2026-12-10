"""promo code management

Revision ID: 0003
Revises: 0002
"""

from alembic import op
import sqlalchemy as sa


revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Promokodlar jadvalini yaratish
    op.create_table(
        "promo_codes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(128), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )

    # Users jadvaliga tashqi kalit bilan yangi ustun qo'shish
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(
            sa.Column(
                "premium_promo_id",
                sa.Integer(),
                sa.ForeignKey("promo_codes.id"),
                nullable=True,
            )
        )

    # Dastlabki faol promokod
    op.execute(
        sa.text(
            "INSERT INTO promo_codes (code, is_active) "
            "VALUES ('UMIDJOn', TRUE)"
        )
    )


def downgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("premium_promo_id")

    op.drop_table("promo_codes")