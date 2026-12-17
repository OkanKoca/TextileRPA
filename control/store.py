from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

ACTIVE = ("running", "queued", "paused")


@contextmanager
def database():
    with psycopg.connect(row_factory=dict_row, options="-c search_path=rpa", connect_timeout=5) as conn:
        yield conn


def event(db, run_id, message, order_no=None, level="info", screenshot=None):
    db.execute("""INSERT INTO events(run_id,order_no,message,level,screenshot)
                  VALUES (%s,%s,%s,%s,%s)""", (run_id, order_no, message, level, screenshot))


def enqueue(db, scope, source, pause=False, dataset=None, approved_ref=None, step_delay=0):
    row = db.execute("""
        INSERT INTO runs(scope,source,pause_after_invoice,dataset,approved_ref,step_delay_ms)
        VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING id
    """, (scope, source, pause, dataset, approved_ref, step_delay)).fetchone()
    if row:
        event(db, row["id"], "Görev sıraya alındı.")
        return row["id"]


SUMMARY = """
    SELECT r.id, r.scope, r.source, r.status, r.created_at, r.finished_at, r.message,
           r.dataset, r.step_delay_ms, coalesce(cardinality(r.orders),0) AS total, count(i.order_no) AS processed,
           count(*) FILTER(WHERE i.status='shipped') AS shipped,
           count(*) FILTER(WHERE i.status='review') AS review,
           count(*) FILTER(WHERE i.status='waiting') AS waiting,
           count(*) FILTER(WHERE i.status='cancelled') AS cancelled,
           count(*) FILTER(WHERE i.status='error') AS errors
    FROM runs r LEFT JOIN items i ON r.id=i.run_id
"""


def summary(db, run_id):
    return db.execute(SUMMARY + " WHERE r.id=%s GROUP BY r.id", (run_id,)).fetchone()


def snapshot():
    with database() as db:
        runs = db.execute(SUMMARY + " GROUP BY r.id ORDER BY r.id DESC LIMIT 100").fetchall()
        schedule = db.execute("SELECT enabled,minutes,next_at FROM schedule").fetchone()
        reviews = db.execute("""
            SELECT id,run_id,order_no,reason,cause,movement,candidates,created_at,dataset
            FROM reviews WHERE resolved_at IS NULL ORDER BY id DESC
        """).fetchall()
    return dict(runs=runs, active_id=next((r["id"] for r in runs if r["status"] in ACTIVE), None),
                schedule=schedule, reviews=reviews)


def details(db, run_id, *, full=False):
    run = summary(db, run_id)
    if not run:
        return None
    run["items"] = db.execute("SELECT * FROM items WHERE run_id=%s ORDER BY order_no", (run_id,)).fetchall()
    run["causes"] = db.execute("""SELECT cause, count(*) AS count FROM items
                                  WHERE run_id=%s AND cause IS NOT NULL
                                  GROUP BY cause ORDER BY count DESC, cause""", (run_id,)).fetchall()
    query = """SELECT id,at,order_no,message,level,screenshot IS NOT NULL AS has_screenshot
               FROM events WHERE run_id=%s ORDER BY id DESC"""
    run["events"] = db.execute(query if full else query + " LIMIT 300", (run_id,)).fetchall()[::-1]
    return run


def daily_records(db, day):
    # Deduplicate across runs before filtering the day, so a retry tomorrow is not new.
    return db.execute("""
        WITH first_seen AS (
            SELECT DISTINCT ON (r.dataset, i.overdue, coalesce(i.tracking, i.order_no))
                   r.dataset, i.*
            FROM items i JOIN runs r ON r.id=i.run_id
            WHERE i.tracking IS NOT NULL OR i.overdue
            ORDER BY r.dataset, i.overdue, coalesce(i.tracking, i.order_no), i.recorded_at
        )
        SELECT * FROM first_seen
        WHERE (recorded_at AT TIME ZONE 'Europe/Istanbul')::date=%s
        ORDER BY recorded_at
    """, (day,)).fetchall()


def daily_causes(db, day):
    # An order counts once per cause, on the day it first needed a person.
    return db.execute("""
        WITH first_seen AS (
            SELECT DISTINCT ON (r.dataset, i.order_no, i.cause) i.cause, i.recorded_at
            FROM items i JOIN runs r ON r.id=i.run_id
            WHERE i.cause IS NOT NULL
            ORDER BY r.dataset, i.order_no, i.cause, i.recorded_at
        )
        SELECT cause, count(*) AS count FROM first_seen
        WHERE (recorded_at AT TIME ZONE 'Europe/Istanbul')::date=%s
        GROUP BY cause ORDER BY count DESC, cause
    """, (day,)).fetchall()


def tick():
    with database() as db:
        due = db.execute("""
            UPDATE schedule SET next_at=now()+minutes*interval '1 minute'
            WHERE enabled AND next_at<=now() RETURNING id
        """).fetchone()
        if due:
            enqueue(db, "all", "schedule")
