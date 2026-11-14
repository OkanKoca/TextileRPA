"""Track when a result was first observed, including runs crossing midnight."""

from alembic import op

revision = "0004_recorded_at"
down_revision = "0003_rpa"


def upgrade():
    op.execute("""
        ALTER TABLE rpa.items ADD COLUMN recorded_at timestamptz;
        UPDATE rpa.items i SET recorded_at=coalesce((
            SELECT min(e.at) FROM rpa.events e
            WHERE e.run_id=i.run_id AND e.order_no=i.order_no AND e.message=i.message
        ),r.finished_at,r.created_at) FROM rpa.runs r WHERE r.id=i.run_id;
        ALTER TABLE rpa.items ALTER COLUMN recorded_at SET NOT NULL,
            ALTER COLUMN recorded_at SET DEFAULT clock_timestamp();
        ALTER TABLE rpa.items ADD COLUMN overdue boolean NOT NULL DEFAULT false;
        UPDATE rpa.items SET overdue=true WHERE message LIKE 'Gecikmiş havale%';
    """)


def downgrade():
    op.drop_column("items", "overdue", schema="rpa")
    op.drop_column("items", "recorded_at", schema="rpa")
