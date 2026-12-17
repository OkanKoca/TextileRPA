import os
from io import BytesIO

from openpyxl import load_workbook

import pytest
from fastapi.testclient import TestClient

from control import store, worker
from control.api import app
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
