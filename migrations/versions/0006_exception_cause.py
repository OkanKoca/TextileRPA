"""Why an order needed a person, as a fixed code for counting."""

from alembic import op

revision = "0006_exception_cause"
down_revision = "0005_step_delay"
CHECK = "CHECK (cause IN ('payment','stock','address','cancellation','mismatch','screen','system'))"


def upgrade():
    op.execute(f"ALTER TABLE rpa.items ADD COLUMN cause text {CHECK}")
    op.execute(f"ALTER TABLE rpa.reviews ADD COLUMN cause text {CHECK}")


def downgrade():
    op.drop_column("reviews", "cause", schema="rpa")
    op.drop_column("items", "cause", schema="rpa")
