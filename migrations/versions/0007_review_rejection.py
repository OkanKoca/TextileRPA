"""Operator can reject a bank movement suggested for an order."""

from alembic import op

revision = "0007_review_rejection"
down_revision = "0006_exception_cause"


def upgrade():
    op.execute("ALTER TABLE rpa.reviews ADD COLUMN rejected boolean NOT NULL DEFAULT false")


def downgrade():
    op.drop_column("reviews", "rejected", schema="rpa")
