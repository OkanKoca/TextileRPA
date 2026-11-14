"""Persistent robot runs, checkpoints and operator decisions."""

import os

from alembic import op
from psycopg import sql

revision = "0003_rpa"
down_revision = "0002_simulation"


def upgrade():
    op.execute("""
        CREATE SCHEMA rpa;
        CREATE TABLE rpa.runs (
            id serial PRIMARY KEY, scope text NOT NULL, source text NOT NULL,
            status text NOT NULL DEFAULT 'queued',
            created_at timestamptz NOT NULL DEFAULT now(), finished_at timestamptz,
            dataset text, orders text[], message text NOT NULL DEFAULT 'Sırada',
            pause_after_invoice boolean NOT NULL DEFAULT false,
            approved_ref text
        );
        CREATE UNIQUE INDEX one_active_run ON rpa.runs ((true))
            WHERE status IN ('queued','running','paused');
        CREATE TABLE rpa.items (
            run_id integer REFERENCES rpa.runs, order_no text,
            status text NOT NULL, message text NOT NULL,
            invoice text, tracking text, carrier text,
            PRIMARY KEY (run_id, order_no)
        );
        CREATE TABLE rpa.events (
            id bigserial PRIMARY KEY, run_id integer REFERENCES rpa.runs,
            at timestamptz DEFAULT clock_timestamp(), order_no text,
            message text NOT NULL, level text NOT NULL, screenshot bytea
        );
        CREATE INDEX events_by_run ON rpa.events (run_id, id);
        CREATE TABLE rpa.reviews (
            id serial PRIMARY KEY, run_id integer REFERENCES rpa.runs, dataset text NOT NULL,
            order_no text NOT NULL, reason text NOT NULL, movement text,
            candidates text[] NOT NULL, created_at timestamptz DEFAULT now(),
            resolved_at timestamptz, note text, chosen_order text, followup integer REFERENCES rpa.runs
        );
        CREATE UNIQUE INDEX open_case ON rpa.reviews (dataset, coalesce(movement,order_no))
            WHERE resolved_at IS NULL;
        CREATE TABLE rpa.schedule (
            id integer PRIMARY KEY CHECK(id=1), enabled boolean DEFAULT false,
            minutes integer NOT NULL DEFAULT 30 CHECK(minutes BETWEEN 1 AND 1440),
            next_at timestamptz
        );
        INSERT INTO rpa.schedule(id) VALUES(1)
    """)
    if os.environ["PGDATABASE"] == "textile_demo":
        conn = op.get_bind().connection.driver_connection
        with conn.cursor() as cur:
            cur.execute(sql.SQL("CREATE ROLE textile_worker LOGIN PASSWORD {}").format(
                sql.Literal(os.environ["RPA_PASSWORD"])))
            cur.execute("GRANT USAGE ON SCHEMA rpa TO textile_worker")
            cur.execute("GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA rpa TO textile_worker")
            cur.execute("GRANT USAGE ON ALL SEQUENCES IN SCHEMA rpa TO textile_worker")


def downgrade():
    for table in ("schedule", "reviews", "events", "items", "runs"):
        op.drop_table(table, schema="rpa")
    op.execute("DROP SCHEMA rpa")
    if os.environ["PGDATABASE"] == "textile_demo":
        op.execute("DROP ROLE textile_worker")
