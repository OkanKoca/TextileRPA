"""Opt-in browser benchmark. Uses only the temporary PostgreSQL test database."""

import json
from collections import Counter
from time import perf_counter

import pytest

from control import store, worker
from test_batch import db
from test_robot import base_url, browser, page, posts

EXPECTED = {
    2: "cancelled", 3: "waiting", 5: "review", 6: "review", 7: "waiting",
    9: "review", 12: "review", 13: "review",
}


@pytest.mark.parametrize("size,trial", [(20, 1), (20, 2), (20, 3), (200, 1), (1000, 1)])
def test_volume(db, base_url, browser, page, posts, size, trial, monkeypatch):
    from simulation import demo
    from simulation.db import Session

    with Session.begin() as session:
        demo.reset(session, *demo.current(session, locked=True), count=size)
    blocks = size // 20
    run_id = store.enqueue(db, "all", "manual")
    run = worker.claim(db)
    print(f"START {size} x {trial}", flush=True)
    saved = worker.persist

    def progress(*args):
        saved(*args)
        count = int(args[3].split("-")[1]) - 1000
        if count % 100 == 0:
            print(f"PROGRESS {count}/{size} {perf_counter()-started:.1f}s", flush=True)

    monkeypatch.setattr(worker, "persist", progress)
    started = perf_counter()
    worker.execute(db, run, page, base_url)
    elapsed = perf_counter() - started
    summary = store.summary(db, run_id)
    assert summary["status"] == "completed", summary
    actual = {row["order_no"]: row["status"] for row in db.execute(
        "SELECT order_no, status FROM items WHERE run_id=%s", (run_id,))}
    expected = {f"SIP-{1001+i}": EXPECTED.get(i % 20 + 1, "shipped") for i in range(size)}
    assert actual == expected
    assert posts.count("/erp/fatura") == 11 * blocks
    assert posts.count("/kargo/gonder") == 12 * blocks
    assert posts.count("/erp/transfer") == posts.count("/magaza/odeme") == blocks
    assert posts.count("/erp/iptal") == blocks
    checks = db.execute("""
        SELECT (SELECT count(*) FROM erp.invoices) AS invoices,
               (SELECT count(DISTINCT tracking) FROM cargo.shipments) AS packages,
               (SELECT count(*) FROM bank.movements WHERE matched IS NOT NULL
                    AND matched <> replace(ref,'HV-', 'SIP-')) AS wrong_matches,
               (SELECT count(*) FROM reviews WHERE run_id=%s) AS cases,
               (SELECT count(*) FROM items WHERE run_id=%s AND overdue) AS overdue,
               (SELECT count(DISTINCT order_no) FROM events WHERE run_id=%s) AS logged,
               (SELECT count(*) FROM events WHERE run_id=%s AND message LIKE 'Bağlantı sorunu%%') AS retries
    """, (run_id,) * 4).fetchone()
    assert checks["packages"] == checks["invoices"] == 12 * blocks
    assert checks["wrong_matches"] == 0 and checks["cases"] == 4 * blocks
    assert checks["overdue"] == blocks and checks["logged"] == size
    print("RESULT " + json.dumps(dict(
        trial=trial, size=size, seconds=round(elapsed, 3), dataset=summary["dataset"],
        browser=browser.version, started=summary["created_at"].isoformat(),
        finished=summary["finished_at"].isoformat(), errors=summary["errors"],
        new_invoices=posts.count("/erp/fatura"), **Counter(actual.values()), **checks,
    )), flush=True)
