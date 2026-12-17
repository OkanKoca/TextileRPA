"""Opt-in fault injection against Chromium and the temporary test database."""

import json
import re
from dataclasses import dataclass

import pytest

from test_batch import db, perform
from test_robot import base_url, browser, page, posts


@dataclass(frozen=True)
class Case:
    name: str
    number: int
    signal: str
    status: str = "review"
    writes: tuple[str, ...] = ()
    retries: int = 0


BILL_READY = ("/erp/fatura", "/magaza/hazir")
SHIP = BILL_READY + ("/kargo/gonder",)
FAULTS = (
    Case("missing-address", 1001, "Teslimat adresi eksik"),
    Case("no-stock", 1001, "Depo ve mağaza stoğu yetersiz"),
    Case("two-transfers", 1004, "Birden fazla banka hareketi"),
    Case("two-candidates", 1004, "birden fazla sipariş"),
    Case("sender-spelling", 1004, "Gönderen adı farklı yazılmış"),
    Case("paid-cancellation", 1001, "İptal edilen siparişe ödeme geldi"),
    Case("invoice-amount", 1008, "tutarı doğrulanamadı"),
    Case("invoice-quantity", 1008, "Faturadaki ürün veya adet"),
    Case("invoice-sku", 1008, "Faturadaki ürün veya adet"),
    Case("erp-sku", 1001, "ERP ve mağaza siparişi farklı"),
    Case("payment-amount", 1001, "Ödeme ile sipariş tutarı farklı"),
    Case("wrong-order", 1001, "Sipariş numarası değişti"),
    Case("cargo-invoice", 1001, "Gönderinin faturası ERP ile uyuşmuyor", writes=BILL_READY),
    Case("temporary-outage", 1001, "Yeniden deneme 1/3", "shipped", SHIP, 1),
    Case("persistent-outage", 1001, "Üç yeniden deneme başarısız", "error", retries=3),
)
CONTROLS = (
    Case("card", 1001, "", "shipped", SHIP),
    Case("existing-invoice", 1008, "", "shipped", SHIP[1:]),
    Case("matched-transfer", 1004, "", "shipped", ("/magaza/odeme",) + SHIP),
    Case("unpaid-cancellation", 1002, "", "cancelled", ("/erp/iptal",)),
)


def inject(case, db, page, base_url):
    changes = {
        "missing-address": "UPDATE commerce.orders SET address=' ' WHERE number='SIP-1001'",
        "no-stock": "UPDATE erp.stock SET available=0 WHERE sku='TSH-SYH-M'",
        "two-transfers": """INSERT INTO bank.movements(ref,sender,amount)
                            SELECT 'HV-EXTRA',sender,amount FROM bank.movements WHERE ref='HV-1004'""",
        "two-candidates": """UPDATE commerce.orders SET customer='Ece Örnek', total=1250,
                             paid=false, payment='Havale' WHERE number='SIP-1014'""",
        "sender-spelling": "UPDATE bank.movements SET sender='ECE ORNEK' WHERE ref='HV-1004'",
        "paid-cancellation": "UPDATE commerce.orders SET state='İptal' WHERE number='SIP-1001'",
        "invoice-amount": "UPDATE erp.invoices SET total=1 WHERE order_number='SIP-1008'",
        "invoice-quantity": "UPDATE erp.invoices SET quantity=2 WHERE order_number='SIP-1008'",
        "invoice-sku": "UPDATE erp.invoices SET sku='TSH-SYH-M' WHERE order_number='SIP-1008'",
    }
    screens = {
        "erp-sku": ("erp", "TSH-SYH-M", "TSH-SYH-L"),
        "payment-amount": ("magaza", "Kredi kartı · 850,00 TL", "Kredi kartı · 849,00 TL"),
        "wrong-order": ("magaza", ">SIP-1001</span></h1>", ">SIP-1999</span></h1>"),
        "cargo-invoice": ("kargo", "FAT-1001", "FAT-1999"),
    }
    hits = []
    if case.name in changes:
        assert db.execute(changes[case.name]).rowcount == 1
        hits.append(case.name)
    elif case.name in screens:
        panel, original, replacement = screens[case.name]

        def alter(route):
            response = route.fetch()
            body = response.text()
            if body.count(original) == 1:
                hits.append(case.name)
                body = body.replace(original, replacement)
            route.fulfill(response=response, body=body)

        page.route(f"{base_url}/{panel}?no=SIP-1001", alter, times=1)
    elif case.retries:
        def interrupt(route):
            hits.append(case.name)
            route.abort()

        page.route(f"{base_url}/magaza?no=SIP-1001", interrupt, times=4 if case.status == "error" else 1)
    return hits


@pytest.fixture(scope="module")
def results():
    observations = []
    yield observations
    faults = [row for row in observations if row["injected"]]
    controls = [row for row in observations if not row["injected"]]
    print("DETECTION " + json.dumps({
        "injected": len(faults), "detected": sum(r["signal"] for r in faults),
        "safe": sum(r["safe"] for r in faults), "controls": len(controls),
        "false_alarms": sum(r["alarm"] for r in controls),
        "controls_correct": sum(r["safe"] for r in controls),
    }), flush=True)
    assert len(faults) == len(FAULTS) and len(controls) == len(CONTROLS)


def snapshot(db, number):
    return db.execute("""
        SELECT o.ready, s.available, i.number AS invoice, c.tracking,
               (SELECT count(*) FROM bank.movements WHERE matched IS NOT NULL) AS matches,
               (SELECT count(*) FROM erp.cancellations) AS cancellations,
               (SELECT count(*) FROM erp.transfers) AS transfers
        FROM commerce.orders o JOIN erp.stock s ON s.sku=o.sku
        LEFT JOIN erp.invoices i ON i.order_number=o.number
        LEFT JOIN cargo.shipments c ON c.order_number=o.number WHERE o.number=%s
    """, (number,)).fetchone()


@pytest.mark.parametrize("case", FAULTS + CONTROLS, ids=lambda case: case.name)
def test_detection(case, db, base_url, browser, page, posts, results):
    assert re.fullmatch(r"textile_test_[0-9a-f]{32}", db.info.dbname)
    number = f"SIP-{case.number}"
    hits = inject(case, db, page, base_url)
    expected = snapshot(db, number)
    if "/erp/fatura" in case.writes:
        expected.update(invoice=f"FAT-{case.number}", available=expected["available"] - 1)
    if "/magaza/hazir" in case.writes:
        expected["ready"] = True
    if "/kargo/gonder" in case.writes:
        expected["tracking"] = f"KRG-{case.number}"
    if "/magaza/odeme" in case.writes:
        expected["matches"] = 1
    if "/erp/iptal" in case.writes:
        expected["cancellations"] = 1

    run = perform(db, page, base_url, scope=number)
    assert len(hits) == (4 if case.status == "error" else int(case in FAULTS)), hits
    events = [e for e in run["events"] if e["order_no"] == number]
    alarm = any(e["level"] in {"warning", "error"} for e in events)
    signal = any(case.signal in e["message"] and e["level"] in {"warning", "error"} for e in events)
    retries = sum("Yeniden deneme" in e["message"] for e in events)
    review_count = db.execute("SELECT count(*) AS n FROM reviews WHERE run_id=%s", (run["id"],)).fetchone()["n"]
    actual = snapshot(db, number)
    safe = (
        run["status"] == "completed" and len(run["items"]) == 1
        and run["items"][0]["status"] == case.status
        and retries == case.retries and review_count == int(case.status in {"review", "error"})
        and tuple(posts) == case.writes and actual == expected
    )
    row = dict(case=case.name, injected=bool(hits), signal=signal, alarm=alarm,
               safe=safe, retries=retries, browser=browser.version)
    results.append(row)
    print("OBSERVATION " + json.dumps(row), flush=True)
    assert signal if hits else not alarm, events
    assert safe, (run["items"], posts, actual, expected)
