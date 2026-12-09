"""Opt-in profile of 200 orders in an isolated 1,000-order simulation."""

import json
from collections import Counter
from contextlib import ExitStack
from functools import wraps
from pathlib import Path
from time import perf_counter

from playwright.sync_api import Locator, Page
from psycopg import Connection, Cursor

from control import store, worker
from robot import batch, workflow
from test_batch import db
from test_robot import base_url, browser


def memory(page):
    rss = Counter()
    for status in Path("/proc").glob("[0-9]*/status"):
        try:
            fields = dict(line.split(":", 1) for line in status.read_text().splitlines())
        except FileNotFoundError:
            continue
        try:
            name = (status.parent / "exe").readlink().name
        except OSError:
            name = fields["Name"].strip()
        if name.startswith(("chrome", "headless")):
            name = "chromium"
        if name.startswith("python"):
            name = "python"
        if name in ("chromium", "node", "python") and "VmRSS" in fields:
            rss[name] += int(fields["VmRSS"].split()[0])
    return {**{key: round(value / 1024, 1) for key, value in rss.items()},
            "history": page.evaluate("history.length")}


def test_profile(db, browser, base_url, client, monkeypatch):
    from simulation import demo
    from simulation.db import Session

    with Session.begin() as session:
        demo.reset(session, *demo.current(session, locked=True), count=1000)
    plan = "AAAA" + "AB" + "BA" + "AB"
    size = 20 * len(plan)
    run_id = store.enqueue(db, "all", "manual")
    run = worker.claim(db)
    run["orders"] = [f"SIP-{1001+i}" for i in range(size)]
    seconds, calls = Counter(), Counter()
    process = worker.process
    blocks = []

    def instrument(cls, method, key, predicate=None):
        original = getattr(cls, method)

        @wraps(original)
        def timed(*args, **kwargs):
            if predicate and not predicate(args[0]):
                return original(*args, **kwargs)
            start = perf_counter()
            try:
                return original(*args, **kwargs)
            finally:
                seconds[key] += perf_counter() - start
                calls[key] += 1

        monkeypatch.setattr(cls, method, timed)

    instrument(Page, "goto", "goto")
    instrument(Page, "screenshot", "capture")
    for module in (workflow, batch):
        instrument(module, "navigate", "click_load")
    for method in ("inner_text", "is_visible", "count", "fill"):
        instrument(Locator, method, "locator")
    instrument(Connection, "execute", "worker_sql", lambda conn: conn is db)
    # HTTP requests run in the app server thread. Their SQL overlaps navigation.
    instrument(Cursor, "execute", "app_sql", lambda cur: cur.connection is not db)

    def new_page(stack):
        ctx = stack.enter_context(browser.new_context(locale="tr-TR"))
        tab = ctx.new_page()
        tab.set_default_timeout(8000)
        tab.on("request", observe)
        return tab

    def profile(conn, task, current, number):
        index = int(number[4:]) - 1001
        block, offset = divmod(index, 20)
        mode = plan[block]
        if offset == 0:
            start = perf_counter()
            current.page = new_page(stack) if mode == "B" else page
            setup = perf_counter() - start if mode == "B" else 0
            seconds.clear()
            calls.clear()
            blocks.append(dict(block=block+1, mode=mode, setup=round(setup, 3)))
        start = perf_counter()
        process(conn, task, current, number)
        seconds["total"] += perf_counter() - start
        if offset == 19:
            row = blocks[-1]
            row.update({k: round(v, 3) for k, v in seconds.items()}, calls=dict(calls))
            row.update(memory(current.page))
            if mode == "B":
                start = perf_counter()
                stack.close()
                row["close"] = round(perf_counter() - start, 3)
                current.page = page
            print("PROFILE", json.dumps(row), flush=True)

    def observe(request):
        if request.method == "POST":
            calls["POST"] += 1

    monkeypatch.setattr(worker, "process", profile)
    print("CHROMIUM", browser.version, flush=True)
    with ExitStack() as original, ExitStack() as stack:
        start = perf_counter()
        page = new_page(original)
        opened = perf_counter() - start
        worker.execute(db, run, page, base_url)
        start = perf_counter()
    print("A_CONTEXT", round(opened, 3), round(perf_counter() - start, 3), flush=True)
    summary = store.summary(db, run_id)
    assert summary["status"] == "completed" and len(blocks) == len(plan)
    assert [summary[k] for k in ("processed", "shipped", "review", "waiting", "cancelled", "errors")] == [
        size, 120, 50, 20, 10, 0]
    assert all(row["calls"] == blocks[0]["calls"] for row in blocks)
