
"""Link payments to cards.

Revision ID: 5349e31eb013
Revises: 87155225a172
"""

from alembic import op
import sqlalchemy as sa


revision = "5349e31eb013"
down_revision = "87155225a172"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("payments") as batch_op:
        batch_op.add_column(
            sa.Column(
                "card_id",
                sa.Integer(),
                nullable=True,
            )
        )

        batch_op.create_index(
            "ix_payments_card_id",
            ["card_id"],
            unique=False,
        )

        batch_op.create_foreign_key(
            "fk_payments_card_id_payment_cards",
            "payment_cards",
            ["card_id"],
            ["id"],
        )


def downgrade() -> None:
    with op.batch_alter_table("payments") as batch_op:
        batch_op.drop_constraint(
            "fk_payments_card_id_payment_cards",
            type_="foreignkey",
        )

        batch_op.drop_index(
            "ix_payments_card_id"
        )

        batch_op.drop_column(
            "card_id"
        )
