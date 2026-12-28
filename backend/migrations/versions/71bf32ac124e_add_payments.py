"""Add Stripe Checkout payments and confirmed bookings to existing holds."""
from alembic import op
import sqlalchemy as sa

revision = "71bf32ac124e"
down_revision = "83eb02d091bc"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "payments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("event_id", sa.Integer(), sa.ForeignKey("events.id"), nullable=False),
        sa.Column("seats", sa.ARRAY(sa.String(2)), nullable=False),
        sa.Column("amount_cents", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("session_id", sa.String(), unique=True, nullable=False),
        sa.Column("intent_id", sa.String(), unique=True),
        sa.Column("refund_id", sa.String(), unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_payments_event_id", "payments", ["event_id"])
    op.create_table(
        "bookings",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("payment_id", sa.Uuid(), sa.ForeignKey("payments.id"), nullable=False, unique=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.add_column("reservations", sa.Column("hold_id", sa.Uuid()))
    op.add_column("reservations", sa.Column("unit_cents", sa.Integer()))
    op.add_column("reservations", sa.Column("booking_id", sa.Uuid()))
    op.create_foreign_key("fk_reservation_booking", "reservations", "bookings", ["booking_id"], ["id"])
    op.create_index("ix_reservations_hold_id", "reservations", ["hold_id"])


def downgrade():
    op.drop_index("ix_reservations_hold_id", table_name="reservations")
    op.drop_constraint("fk_reservation_booking", "reservations", type_="foreignkey")
    for column in ("booking_id", "unit_cents", "hold_id"):
        op.drop_column("reservations", column)
    op.drop_table("bookings")
    op.drop_table("payments")
