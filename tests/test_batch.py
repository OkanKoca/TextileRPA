import os
from io import BytesIO

from openpyxl import load_workbook

import pytest
from fastapi.testclient import TestClient

from control import store, worker
from control.api import app
from robot.batch import name_key
from test_robot import base_url, browser, page, posts


@pytest.fixture
def db(application):
    assert os.environ["PGDATABASE"].startswith("textile_test_")
    with store.database() as conn:
        conn.autocommit = True
        conn.execute("TRUNCATE runs CASCADE")
        yield conn


def perform(db, page, base_url, scope="all", pause=False, step_delay=0):
    run_id = store.enqueue(db, scope, "manual", pause, step_delay=step_delay)
    worker.execute(db, worker.claim(db), page, base_url)
    return store.details(db, run_id)


def test_full_batch_retries_repeats_and_manual_choice(db, base_url, page, posts):
    page.route("**/erp?no=SIP-1010", lambda route: route.abort(), times=1)
    run = perform(db, page, base_url)
    assert run["status"] == "completed"
    assert [run[k] for k in ("processed", "shipped", "waiting", "review", "cancelled", "errors")] == [
        20, 12, 2, 5, 1, 0]
    assert any("Yeniden deneme 1/3" in e["message"] for e in run["events"])
    assert {i["order_no"]: i["cause"] for i in run["items"] if i["status"] == "review"} == {
        "SIP-1005": "payment", "SIP-1006": "stock", "SIP-1009": "cancellation",
        "SIP-1012": "address", "SIP-1013": "payment"}
    assert posts.count("/erp/fatura") == 11
    assert posts.count("/kargo/gonder") == 12
    assert posts.count("/magaza/odeme") == 1
    assert posts.count("/erp/transfer") == 1
    posts.clear()
    assert perform(db, page, base_url)["shipped"] == 12
    assert not posts
    reviews = store.snapshot()["reviews"]
    assert len(reviews) == 4
    case, = [c for c in reviews if c["movement"]]
    assert case["candidates"] == ["SIP-1005", "SIP-1013"]
    with TestClient(app) as api:
        report = api.get("/api/reports/daily.xlsx")
        book = load_workbook(BytesIO(report.content))
        assert dict(book["Günlük özet"].values)["Benzersiz paket"] == 12
        assert book["Gönderiler"].max_row == 13
        assert book["Müşteri hizmetleri"].max_row == 2
        assert book["Müşteri hizmetleri"]["B2"].value == "SIP-1003"
        book.close()
        decision = api.post(f"/api/reviews/{case['id']}/resolve",
                            json={"order_no": "SIP-1013", "note": "Dekont kontrol edildi."})
        assert decision.status_code == 200
    worker.execute(db, worker.claim(db), page, base_url)
    item, = store.details(db, decision.json()["run_id"])["items"]
    assert item["tracking"] == "KRG-1013"
    assert perform(db, page, base_url, "SIP-1005")["waiting"] == 1
    assert posts.count("/magaza/odeme") == 1


def test_pause_and_restart_after_invoice(db, base_url, page, posts):
    run = perform(db, page, base_url, "SIP-1011", True)
    assert run["status"] == "paused"
    assert posts == ["/erp/fatura"]
    with TestClient(app) as api:
        assert api.post(f"/api/runs/{run['id']}/resume").status_code == 200
    worker.claim(db)
    worker.recover(db)
    worker.execute(db, worker.claim(db), page, base_url)
    assert store.summary(db, run["id"])["shipped"] == 1
    assert posts == ["/erp/fatura", "/magaza/hazir", "/kargo/gonder"]


def test_reset_between_pause_and_resume(db, base_url, page, posts, client):
    from simulation import demo
    from simulation.db import Session

    run = perform(db, page, base_url, "SIP-1011", True)
    with Session.begin() as session:
        demo.reset(session, *demo.current(session, locked=True))
    with TestClient(app) as api:
        assert api.post(f"/api/runs/{run['id']}/resume").status_code == 200
    worker.execute(db, worker.claim(db), page, base_url)
    result = store.details(db, run["id"])
    assert result["status"] == "failed" and "Veri seti değişti" in result["message"]
    assert posts == ["/erp/fatura"]


def test_step_delay_changes_pace_not_result(db, base_url, page, posts, client, monkeypatch):
    from simulation import demo
    from simulation.db import Session

    waits = []
    monkeypatch.setattr(worker, "sleep", waits.append)
    fields = ("status", "message", "invoice", "tracking", "carrier")
    results = []
    for delay in (0, 1800):
        with Session.begin() as session:
            demo.reset(session, *demo.current(session, locked=True))
        posts.clear()
        waits.clear()
        item, = perform(db, page, base_url, "SIP-1001", step_delay=delay)["items"]
        results.append(([item[k] for k in fields], list(posts), 1.8 in waits))
    # Retry back-off also sleeps, so only the demonstration wait is checked.
    assert results[0][:2] == results[1][:2]
    assert results[0][0][0] == "shipped"
    assert (results[0][2], results[1][2]) == (False, True)


def test_sender_spelling_waits_for_operator_approval(db, base_url, page, posts, client):
    db.execute("UPDATE bank.movements SET sender='ECE ORNEK' WHERE ref='HV-1004'")
    item, = perform(db, page, base_url, "SIP-1004")["items"]
    assert item["status"] == "review" and "Gönderen adı farklı yazılmış · ECE ORNEK" in item["message"]
    assert item["cause"] == "payment"
    assert not posts
    case, = store.snapshot()["reviews"]
    assert (case["movement"], case["candidates"]) == ("HV-1004", ["SIP-1004"])
    with TestClient(app) as api:
        decision = api.post(f"/api/reviews/{case['id']}/resolve",
                            json={"order_no": "SIP-1004", "note": "Dekonttaki ad aynı müşteri."})
        assert decision.status_code == 200
    worker.execute(db, worker.claim(db), page, base_url)
    item, = store.details(db, decision.json()["run_id"])["items"]
    assert item["tracking"] == "KRG-1004"
    assert posts == ["/magaza/odeme", "/erp/fatura", "/magaza/hazir", "/kargo/gonder"]


def test_different_sender_is_not_a_spelling_difference(db, base_url, page, posts, client):
    db.execute("UPDATE bank.movements SET sender='ECE ORNEKLER' WHERE ref='HV-1004'")
    item, = perform(db, page, base_url, "SIP-1004")["items"]
    assert (item["status"], item["message"]) == ("waiting", "Banka havalesi bekleniyor.")
    assert not posts and not store.snapshot()["reviews"]


def test_bank_name_key_folds_case_accents_and_spacing():
    assert name_key("KÂMİL  ORNEK") == name_key("Kâmil Örnek") == name_key("kamil örnek")
    assert name_key("IŞIK") == name_key("Işık")
    assert name_key("ECE ORNEKLER") != name_key("Ece Örnek")


def test_operator_can_reject_a_misspelled_sender(db, base_url, page, posts, client):
    db.execute("UPDATE bank.movements SET sender='ECE ORNEK' WHERE ref='HV-1004'")
    perform(db, page, base_url, "SIP-1004")
    case, = store.snapshot()["reviews"]
    with TestClient(app) as api:
        both = {"reject": True, "order_no": "SIP-1004", "note": "Başka müşteri."}
        assert api.post(f"/api/reviews/{case['id']}/resolve", json=both).status_code == 422
        decision = api.post(f"/api/reviews/{case['id']}/resolve", json={"reject": True, "note": "Başka müşteri."})
        assert decision.json() == {"ok": True, "run_id": None}
    assert db.execute("SELECT rejected FROM reviews WHERE id=%s", (case["id"],)).fetchone()["rejected"]
    item, = perform(db, page, base_url, "SIP-1004")["items"]
    assert (item["status"], item["message"]) == ("waiting", "Banka havalesi bekleniyor.")
    assert not posts and not store.snapshot()["reviews"]


def test_misspelled_sender_after_72_hours_also_reports_the_delay(db, base_url, page, posts, client):
    db.execute("UPDATE bank.movements SET sender='ECE ORNEK' WHERE ref='HV-1004'")
    db.execute("UPDATE commerce.orders SET hours=72 WHERE number='SIP-1004'")
    item, = perform(db, page, base_url, "SIP-1004")["items"]
    assert item["status"] == "review" and item["overdue"]
    assert item["message"].startswith("Gecikmiş havale · 72 saat · Ece Örnek · 1.250,00 TL · Gönderen adı farklı")


def test_exact_owner_wins_over_a_spelling_match(db, base_url, page, posts, client):
    db.execute("""UPDATE commerce.orders SET customer='Ece Ornek', total=1250, paid=false, payment='Havale'
                  WHERE number='SIP-1014'""")
    item, = perform(db, page, base_url, "SIP-1014")["items"]
    assert (item["status"], item["message"]) == ("waiting", "Banka havalesi bekleniyor.")
    assert not store.snapshot()["reviews"]
    assert perform(db, page, base_url, "SIP-1004")["items"][0]["tracking"] == "KRG-1004"


def test_spelling_review_closes_once_the_order_is_paid(db, base_url, page, posts, client):
    db.execute("UPDATE bank.movements SET sender='ECE ORNEK' WHERE ref='HV-1004'")
    perform(db, page, base_url, "SIP-1004")
    assert len(store.snapshot()["reviews"]) == 1
    db.execute("UPDATE bank.movements SET sender='Ece Örnek' WHERE ref='HV-1004'")
    assert perform(db, page, base_url, "SIP-1004")["items"][0]["status"] == "shipped"
    assert not store.snapshot()["reviews"]


def test_rejecting_a_shared_transfer_keeps_both_orders_waiting(db, base_url, page, posts, client):
    perform(db, page, base_url, "SIP-1005")
    case, = store.snapshot()["reviews"]
    assert case["candidates"] == ["SIP-1005", "SIP-1013"]
    with TestClient(app) as api:
        decision = api.post(f"/api/reviews/{case['id']}/resolve", json={"reject": True, "note": "Dekont yok."})
        assert decision.status_code == 200
    for number in ("SIP-1005", "SIP-1013"):
        item, = perform(db, page, base_url, number)["items"]
        assert (item["status"], item["message"]) == ("waiting", "Banka havalesi bekleniyor.")
    assert not posts and not store.snapshot()["reviews"]
