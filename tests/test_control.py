import re
from io import BytesIO

import psycopg
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from starlette.websockets import WebSocketDisconnect

from control import store
from control.api import app


@pytest.fixture
def api(application):
    with store.database() as db:
        name = db.execute("SELECT current_database() AS name").fetchone()["name"]
        if not re.fullmatch(r"textile_test_[0-9a-f]{32}", name):
            pytest.fail("Kontrol testleri yalnızca geçici test veritabanında çalışır.")
        db.execute("TRUNCATE rpa.runs CASCADE")
        db.execute("UPDATE rpa.schedule SET enabled=DEFAULT, minutes=DEFAULT, next_at=NULL")
    with TestClient(app) as client:
        yield client


def start(api, scope="all"):
    response = api.post("/api/runs", json={"scope": scope})
    assert response.status_code == 202
    run = response.json()
    assert run["status"] == "queued"
    return run["id"]


def test_pause_resume_and_exclusive_run(api):
    assert api.get("/api/health").json() == {"status": "ok"}
    assert api.post("/api/runs", json={"pause_after_invoice": True}).status_code == 422
    run_id = start(api, "SIP-1001")
    path = f"/api/runs/{run_id}"
    assert api.post(f"{path}/resume").status_code == 409
    assert api.post(f"{path}/pause").json()["status"] == "paused"
    assert api.post(f"{path}/pause").status_code == 409
    assert api.post("/api/runs", json={}).status_code == 409
    assert api.post(f"{path}/resume").json()["status"] == "queued"
    assert api.post("/api/runs", json={}).status_code == 409
    details = api.get(path).json()
    assert details["scope"] == "SIP-1001"
    assert len(details["events"]) == 3
    assert api.get("/api/state").json()["active_id"] == run_id


def test_step_delay_is_bounded_and_kept_on_the_run(api):
    assert api.post("/api/runs", json={"step_delay_ms": -1}).status_code == 422
    assert api.post("/api/runs", json={"step_delay_ms": 3001}).status_code == 422
    response = api.post("/api/runs", json={"scope": "SIP-1001", "step_delay_ms": 800})
    assert response.status_code == 202
    assert response.json()["step_delay_ms"] == 800
    assert api.get("/api/state").json()["runs"][0]["step_delay_ms"] == 800
    report = api.get(f"/api/runs/{response.json()['id']}/report.xlsx")
    book = load_workbook(BytesIO(report.content))
    assert dict(book["Özet"].values)["Adım beklemesi"] == "800 ms"
    book.close()


def test_schedule_only_enqueues_due_work_once(api):
    assert api.get("/api/state").json()["schedule"] == {
        "enabled": False, "minutes": 30, "next_at": None,
    }
    assert api.put("/api/schedule", json={"enabled": True, "minutes": 0}).status_code == 422
    plan = api.put("/api/schedule", json={"enabled": True, "minutes": 5}).json()
    assert plan["next_at"]
    store.tick()
    assert api.get("/api/state").json()["runs"] == []

    for _ in range(3):
        with store.database() as db:
            db.execute("UPDATE schedule SET next_at=now() - interval '1 minute'")
        store.tick()
        store.tick()
        state = api.get("/api/state").json()
        active = [run for run in state["runs"] if run["status"] == "queued"]
        assert len(active) == 1
        assert (active[0]["scope"], active[0]["source"]) == ("all", "schedule")
        with store.database() as db:
            db.execute("UPDATE runs SET status='completed', finished_at=now() WHERE id=%s", (active[0]["id"],))
    assert len(api.get("/api/state").json()["runs"]) == 3
    stopped = api.put("/api/schedule", json={"enabled": False, "minutes": 5}).json()
    assert stopped["next_at"] is None


def test_due_schedule_does_not_interrupt_paused_manual_run(api):
    run_id = start(api)
    api.post(f"/api/runs/{run_id}/pause")
    with store.database() as db:
        db.execute("UPDATE schedule SET enabled=true, next_at=now()")
    store.tick()
    state = api.get("/api/state").json()
    assert state["active_id"] == run_id
    assert len(state["runs"]) == 1
    assert state["runs"][0]["status"] == "paused"


def test_live_state_and_reconnect(api):
    with api.websocket_connect("/ws") as ws:
        assert ws.receive_json()["active_id"] is None
        run_id = start(api)
        assert ws.receive_json()["active_id"] == run_id
    api.post(f"/api/runs/{run_id}/pause")
    with api.websocket_connect("/ws") as ws:
        assert ws.receive_json()["runs"][0]["status"] == "paused"


def test_cross_origin_writes_and_live_access_are_denied(api):
    headers = {"origin": "https://external.invalid"}
    assert api.post("/api/runs", json={}, headers=headers).status_code == 403
    with pytest.raises(WebSocketDisconnect) as closed:
        with api.websocket_connect("/ws", headers=headers):
            pytest.fail("Beklenmeyen WebSocket bağlantısı.")
    assert closed.value.code == 1008
    assert api.get("/api/state").json()["runs"] == []


def test_review_requires_a_candidate_and_enqueues_only_the_chosen_order(api):
    original = start(api)
    with store.database() as db:
        row = db.execute("""
            INSERT INTO reviews(run_id, dataset, order_no, reason, movement, candidates)
            VALUES (%s, 'demo-set', 'SIP-1005', 'İki aday', 'HV-1005', ARRAY['SIP-1005','SIP-1013'])
            RETURNING id
        """, (original,)).fetchone()
    path = f"/api/reviews/{row['id']}/resolve"
    decision = {"order_no": "SIP-1013", "note": "Dekont kontrol edildi."}
    assert api.post(path, json={**decision, "note": " "}).status_code == 422
    assert api.post(path, json={**decision, "order_no": "SIP-1004"}).status_code == 422
    assert api.post(path, json=decision).status_code == 409
    assert len(api.get("/api/state").json()["reviews"]) == 1
    with store.database() as db:
        db.execute("UPDATE runs SET status='completed', finished_at=now() WHERE id=%s", (original,))
    reply = api.post(path, json=decision)
    assert reply.status_code == 200
    followup = reply.json()["run_id"]
    assert followup != original
    assert api.post(path, json=decision).status_code == 409
    state = api.get("/api/state").json()
    assert state["reviews"] == []
    assert state["active_id"] == followup
    with store.database() as db:
        run = db.execute("SELECT scope,dataset,approved_ref FROM runs WHERE id=%s", (followup,)).fetchone()
        assert run == {"scope": "SIP-1013", "dataset": "demo-set", "approved_ref": "HV-1005"}
        review = db.execute("SELECT chosen_order,note FROM reviews WHERE id=%s", (row["id"],)).fetchone()
        assert review == {"chosen_order": "SIP-1013", "note": decision["note"]}


def test_excel_report_and_event_screenshot(api):
    run_id = start(api)
    path = f"/api/runs/{run_id}"
    screen = b"\x89PNG\r\n\x1a\n"
    with store.database() as db:
        db.execute("""
            UPDATE runs SET orders=ARRAY['SIP-1001','SIP-1003'], status='completed',
                            dataset='demo-set', finished_at=now() WHERE id=%s
        """, (run_id,))
        db.execute("""
            INSERT INTO items(run_id,order_no,status,message,invoice,tracking,carrier) VALUES
            (%s,'SIP-1001','shipped','Paket hazır','FAT-1001','KRG-1001','İplik Kargo'),
            (%s,'SIP-1003','waiting','Gecikmiş havale · 72 saat',NULL,NULL,NULL)
        """, (run_id, run_id))
        store.event(db, run_id, "=1+2", "SIP-1003", "warning", screen)
    details = api.get(path).json()
    assert (details["processed"], details["shipped"], details["waiting"]) == (2, 1, 1)
    event = details["events"][-1]
    assert event["has_screenshot"]
    assert api.get(f"{path}/events/{event['id']}/screen.png").content == screen
    assert api.get(f"{path}/events/0/screen.png").status_code == 404

    response = api.get(f"{path}/report.xlsx")
    assert response.status_code == 200
    assert f"TextileRPA-{run_id}.xlsx" in response.headers["content-disposition"]
    book = load_workbook(BytesIO(response.content))
    summary = dict(book["Özet"].values)
    assert summary["Toplam sipariş"] == summary["İşlenen"] == 2
    assert summary["Benzersiz paket"] == summary["İplik Kargo"] == 1
    assert book["Siparişler"]["G2"].value == "KRG-1001"
    assert book["Gecikmiş havaleler"]["A2"].value == "SIP-1003"
    last = book["İşlem geçmişi"]["D3"]
    assert last.value == "=1+2" and last.data_type == "s"
    book.close()


def test_report_counts_why_orders_needed_a_person(api):
    run_id = start(api)
    with store.database() as db:
        db.execute("""UPDATE runs SET orders=ARRAY['SIP-1001','SIP-1005','SIP-1012','SIP-1013'],
                      status='completed', dataset='demo-set', finished_at=now() WHERE id=%s""", (run_id,))
        db.execute("""
            INSERT INTO items(run_id,order_no,status,message,cause) VALUES
            (%s,'SIP-1001','shipped','Paket hazır',NULL),
            (%s,'SIP-1005','review','İki aday var.','payment'),
            (%s,'SIP-1012','review','Teslimat adresi eksik.','address'),
            (%s,'SIP-1013','review','İki aday var.','payment')
        """, (run_id,) * 4)
    with store.database() as db, pytest.raises(psycopg.errors.CheckViolation):
        db.execute("INSERT INTO items(run_id,order_no,status,message,cause) VALUES (%s,'SIP-1002','review','x','other')",
                   (run_id,))
    assert api.get(f"/api/runs/{run_id}").json()["causes"] == [
        {"cause": "payment", "count": 2}, {"cause": "address", "count": 1}]
    book = load_workbook(BytesIO(api.get(f"/api/runs/{run_id}/report.xlsx").content))
    summary = dict(book["Özet"].values)
    assert summary["İnsan gereken"] == "3 / 4 · %75"
    assert (summary["Ödeme"], summary["Adres"]) == (2, 1)
    assert [row[2] for row in book["Siparişler"].values][1:] == [None, "Ödeme", "Adres", "Ödeme"]
    book.close()
    daily = load_workbook(BytesIO(api.get("/api/reports/daily.xlsx").content))
    assert list(daily["İstisna nedenleri"].values) == [("Neden", "Sipariş sayısı"), ("Ödeme", 2), ("Adres", 1)]
    daily.close()
