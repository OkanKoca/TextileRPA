"""Optional wait between robot steps for live demonstrations."""

from alembic import op

revision = "0005_step_delay"
down_revision = "0004_recorded_at"


def upgrade():
    op.execute("""
        ALTER TABLE rpa.runs ADD COLUMN step_delay_ms integer NOT NULL DEFAULT 0
            CHECK (step_delay_ms BETWEEN 0 AND 3000)
    """)


def downgrade():
    op.drop_column("runs", "step_delay_ms", schema="rpa")
