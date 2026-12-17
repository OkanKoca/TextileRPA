import logging
import os
from contextlib import suppress
from time import sleep

from apscheduler.schedulers.background import BackgroundScheduler
from playwright.sync_api import Error as BrowserError, sync_playwright

from robot.batch import Batch, Outcome
from robot.workflow import DatasetChanged, ReviewRequired
from . import store

log = logging.getLogger(__name__)


class Paused(Exception):
    pass


def claim(db):
    return db.execute("""
        UPDATE runs SET status='running',message='Sipariş listesi okunuyor.'
        WHERE status='queued' RETURNING *
    """).fetchone()


def ensure_running(db, run_id):
    if db.execute("SELECT status FROM runs WHERE id=%s", (run_id,)).fetchone()["status"] != "running":
        raise Paused()


def persist(db, run_id, dataset, number, result, screenshot):
    with db.transaction():
        db.execute("""
            INSERT INTO items(run_id,order_no,status,message,invoice,tracking,carrier,overdue,cause)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (run_id, number, result.status, result.message, result.invoice,
              result.tracking, result.carrier, result.overdue, result.cause))
        level = {"review": "warning", "error": "error"}.get(result.status, "info")
        store.event(db, run_id, result.message, number, level, screenshot)
        if result.status in ("review", "error"):
            db.execute("""
                INSERT INTO reviews(run_id,dataset,order_no,reason,movement,candidates,cause)
                VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING
            """, (run_id, dataset, number, result.message, result.movement, list(result.candidates),
                  result.cause))
        else:
            db.execute("""
                UPDATE reviews SET resolved_at=now(),note='Yeni çalışmada doğrulandı.'
                WHERE dataset=%s AND resolved_at IS NULL AND (
                    (order_no=%s AND movement IS NULL) OR (movement IS NOT NULL AND candidates=ARRAY[%s]::text[]))
            """, (dataset, number, number))


def capture(page):
    with suppress(BrowserError):
        return page.screenshot(timeout=2500)


def process(db, run, batch, number):
    run_id = run["id"]

    def report(message):
        store.event(db, run_id, message, number)
        if run["step_delay_ms"]:
            # Demonstration pacing only. Benchmarks enqueue runs with the default of zero.
            sleep(run["step_delay_ms"] / 1000)
        ensure_running(db, run_id)

    def checkpoint(invoice):
        if run["pause_after_invoice"]:
            with db.transaction():
                message = f"{invoice} doğrulandı. Kesinti deneyi için duraklatıldı."
                db.execute("""UPDATE runs SET status='paused',pause_after_invoice=false,message=%s
                              WHERE id=%s""", (message, run_id))
                store.event(db, run_id, message, number)
            raise Paused()

    rejected = {(row["order_no"], row["movement"]) for row in db.execute("""
        SELECT DISTINCT unnest(candidates) AS order_no, movement FROM reviews WHERE rejected AND dataset=%s
    """, (batch.dataset,))}
    for attempt in range(4):
        ensure_running(db, run_id)
        try:
            result = batch.process(number, report, checkpoint, run["approved_ref"], rejected)
            break
        except ReviewRequired as exc:
            result = Outcome("review", str(exc), cause=exc.cause)
            break
        except BrowserError as exc:
            if attempt == 3:
                result = Outcome("error", "Ekran açılamadı. Üç yeniden deneme başarısız oldu.", cause="system")
                break
            store.event(db, run_id, f"Bağlantı sorunu · Yeniden deneme {attempt+1}/3 · "
                        + str(exc).splitlines()[0][:180], number, "warning")
            sleep(0.5 * 2**attempt)
    screenshot = capture(batch.page) if result.status in ("review", "error") else None
    persist(db, run_id, batch.dataset, number, result, screenshot)


def execute(db, run, page, origin):
    run_id = run["id"]
    try:
        batch = Batch(page, origin, run["dataset"])
        orders = run["orders"] or (list(batch.orders) if run["scope"] == "all" else [run["scope"]])
        if not batch.orders.keys() >= set(orders):
            raise ReviewRequired("İstenen sipariş listede bulunamadı.")
        with db.transaction():
            db.execute("""UPDATE runs SET dataset=%s,orders=%s WHERE id=%s""",
                       (batch.dataset, orders, run_id))
            db.execute("""UPDATE reviews SET resolved_at=now(),note='Veri seti değişti.'
                          WHERE resolved_at IS NULL AND dataset<>%s""", (batch.dataset,))
            done = {row["order_no"] for row in db.execute(
                "SELECT order_no FROM items WHERE run_id=%s", (run_id,))}
            store.event(db, run_id, f"Veri seti {batch.dataset} · {len(orders)-len(done)} sipariş kaldı.")
        for number in orders:
            if number in done:
                continue
            ensure_running(db, run_id)
            db.execute("UPDATE runs SET message=%s WHERE id=%s AND status='running'",
                       (f"{number} işleniyor.", run_id))
            process(db, run, batch, number)
        finish(db, run_id, "completed", "Çalışma tamamlandı.")
    except Paused:
        return
    except (DatasetChanged, ReviewRequired) as exc:
        finish(db, run_id, "failed", str(exc), capture(page))


def finish(db, run_id, status, message, screen=None):
    with db.transaction():
        if db.execute("""UPDATE runs SET status=%s,finished_at=now(),message=%s
                         WHERE id=%s AND status='running' RETURNING id""",
                      (status, message, run_id)).fetchone():
            store.event(db, run_id, message, level="error" if status == "failed" else "info", screenshot=screen)


def recover(db):
    with db.transaction():
        row = db.execute("""UPDATE runs SET status='queued',message='Kesintiden devam ediliyor.'
                            WHERE status='running' RETURNING id""").fetchone()
        if row:
            store.event(db, row["id"], "Robot yeniden başladı. Tamamlanan siparişler atlanacak.", level="warning")


def main():
    with store.database() as db:
        db.autocommit = True
        if not db.execute("SELECT pg_try_advisory_lock(421006) AS locked").fetchone()["locked"]:
            raise RuntimeError("Başka bir robot çalışıyor.")
        recover(db)
        scheduler = BackgroundScheduler(timezone="UTC")
        scheduler.add_job(store.tick, "interval", seconds=2, max_instances=1, coalesce=True)
        scheduler.start()
        try:
            while True:
                run = claim(db)
                if not run:
                    sleep(1)
                    continue
                try:
                    with sync_playwright() as driver:
                        browser = driver.chromium.launch()
                        try:
                            page = browser.new_page(locale="tr-TR")
                            execute(db, run, page, os.environ["DEMO_ORIGIN"])
                        finally:
                            browser.close()
                except Exception:
                    log.exception("Çalışma %s durdu", run["id"])
                    finish(db, run["id"], "failed", "Robot durdu. Servis günlüklerini kontrol edin.")
        finally:
            scheduler.shutdown()


if __name__ == "__main__":
    main()
