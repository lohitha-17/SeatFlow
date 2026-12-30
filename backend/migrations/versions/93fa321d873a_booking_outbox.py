"""Queue confirmed bookings in the settlement transaction."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "93fa321d873a"
down_revision = "71bf32ac124e"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "booking_outbox",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("booking_id", sa.Uuid(), sa.ForeignKey("bookings.id"), unique=True, nullable=False),
        sa.Column("payload", JSONB(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("published_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_booking_outbox_next_attempt_at", "booking_outbox", ["next_attempt_at"])


def downgrade():
    op.drop_table("booking_outbox")
