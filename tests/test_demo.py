import re
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import func, select


def csrf(client):
    html = client.get("/erp").text
    return {"csrf_token": re.search(r'name="csrf_token" value="([^"]+)"', html)[1]}


def state():
    from simulation import demo
    from simulation.db import Invoice, Session

    with Session() as db:
        order, stock, _ = demo.current(db)
        count = db.scalar(select(func.count()).select_from(Invoice).where(Invoice.order_number == order.number))
        return stock.available, count, order.ready


def test_manual_flow(client):
    assert client.get("/health").json() == {"status": "ok"}
    shop = client.get("/")
    assert "SIP-1001" in shop.text and "850,00 TL" in shop.text
    data = csrf(client)
    assert state() == (15, 0, False)
    invoice = client.post("/erp/fatura", data=data)
    assert invoice.history[0].status_code == 303
    assert "FAT-1001" in invoice.text and "Kalan stok · 14 adet" in invoice.text
    assert state() == (14, 1, False)
    for _ in range(2):
        assert "Kargo Hazır" in client.post("/magaza/hazir", data=data).text
    assert state() == (14, 1, True)
    client.post("/demo/sifirla", data=data)
    assert state() == (15, 0, False)
    assert client.post("/erp/fatura", data=data).status_code == 403
    assert state() == (15, 0, False)


def test_no_shipment_without_invoice(client):
    assert client.post("/magaza/hazir", data=csrf(client)).status_code == 409
    assert state() == (15, 0, False)


def test_double_submit_and_restart(client):
    from simulation import demo

    data = csrf(client)
    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(pool.map(lambda _: client.post("/erp/fatura", data=data), range(2)))
    assert all(r.status_code == 200 and "FAT-1001" in r.text for r in replies)
    demo.initialize()
    assert client.post("/erp/fatura", data=data).status_code == 200
    assert state() == (14, 1, False)


@pytest.mark.parametrize("block", ["payment", "address", "stock"])
def test_ineligible_order(client, block):
    from simulation import demo
    from simulation.db import Session

    with Session.begin() as db:
        order, stock, _ = demo.current(db, locked=True)
        if block == "payment":
            order.paid = False
        elif block == "address":
            order.address = " "
        else:
            stock.available = 0
    before = state()
    assert client.post("/erp/fatura", data=csrf(client)).status_code == 409
    assert state() == before


def test_invoice_conflict(client):
    from simulation import demo
    from simulation.db import Session

    data = csrf(client)
    client.post("/erp/fatura", data=data)
    with Session.begin() as db:
        _, _, invoice = demo.current(db, locked=True)
        invoice.total = 1
    assert client.post("/magaza/hazir", data=data).status_code == 409
    assert state() == (14, 1, False)


def test_invalid_form(client):
    client.get("/")
    assert client.post("/erp/fatura", data={"csrf_token": "old"}).status_code == 403
    assert state() == (15, 0, False)


def test_rollback(client):
    from simulation import demo
    from simulation.db import Session

    with pytest.raises(RuntimeError):
        with Session.begin() as db:
            demo.issue(db, *demo.current(db, locked=True))
            db.flush()
            raise RuntimeError("Kayıt kesintisi")
    assert state() == (15, 0, False)
