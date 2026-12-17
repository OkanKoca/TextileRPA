import re

import pytest
from fastapi.testclient import TestClient

from control import store
from control.api import app


@pytest.fixture
def api(application):
    with store.database() as db:
        name = db.execute("SELECT current_database() AS name").fetchone()["name"]
        if not re.fullmatch(r"textile_test_[0-9a-f]{32}", name):
            pytest.fail("Doğrulama testleri yalnızca geçici test veritabanında çalışır.")
        db.execute("TRUNCATE rpa.runs CASCADE")
        db.execute("UPDATE rpa.schedule SET enabled=DEFAULT, minutes=DEFAULT, next_at=NULL")
    with TestClient(app) as client:
        yield client


@pytest.mark.parametrize("scope", ["SIP-12", "sip-1001", "SIP-10011", "ALL", ""])
def test_start_rejects_malformed_scope(api, scope):
    assert api.post("/api/runs", json={"scope": scope}).status_code == 422
    assert api.get("/api/state").json()["runs"] == []


@pytest.mark.parametrize("body", [
    {"enabled": True, "minutes": 1441},
    {"enabled": True, "minutes": -5},
    {"enabled": True},
    {"minutes": 30},
])
def test_schedule_rejects_out_of_range_or_missing_values(api, body):
    assert api.put("/api/schedule", json=body).status_code == 422
    assert api.get("/api/state").json()["schedule"]["enabled"] is False


def test_review_decision_limits(api):
    with store.database() as db:
        run_id = store.enqueue(db, "SIP-1003", "manual")
        review_id = db.execute("""
            INSERT INTO reviews(run_id,dataset,order_no,reason,candidates)
            VALUES (%s,'D-TEST','SIP-1003','Adres eksik.','{}') RETURNING id
        """, (run_id,)).fetchone()["id"]
    path = f"/api/reviews/{review_id}/resolve"
    assert api.post(path, json={"note": "x" * 501}).status_code == 422
    assert api.post(path, json={"order_no": "1003", "note": "Kontrol edildi."}).status_code == 422
    assert api.post("/api/reviews/999999/resolve", json={"note": "Kontrol edildi."}).status_code == 409
    assert api.post(path, json={"reject": True, "note": "Hareket yok."}).status_code == 422
    with store.database() as db:
        transfer = db.execute("""
            INSERT INTO reviews(run_id,dataset,order_no,reason,movement,candidates)
            VALUES (%s,'D-TEST','SIP-1004','Ad farklı.','HV-1004','{SIP-1004}') RETURNING id
        """, (run_id,)).fetchone()["id"]
    # The queued run could reopen the case, so a rejection waits for it.
    reject = api.post(f"/api/reviews/{transfer}/resolve", json={"reject": True, "note": "Başka kişi."})
    assert reject.status_code == 409
    assert api.post(path, json={"note": "Adres müşteriden alındı."}).json() == {"ok": True, "run_id": None}
    assert [r["id"] for r in api.get("/api/state").json()["reviews"]] == [transfer]


def test_unknown_runs_and_untrusted_hosts(api):
    assert api.get("/api/runs/999999").status_code == 404
    assert api.get("/api/runs/999999/report.xlsx").status_code == 404
    assert api.post("/api/runs/999999/pause").status_code == 409
    assert api.get("/api/state", headers={"host": "textile.example"}).status_code == 400
