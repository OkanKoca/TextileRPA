import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import delete, func, select


@pytest.fixture
def post(client):
    token = re.search(r'name="csrf_token" value="([^"]+)"', client.get("/siparisler").text)[1]

    def submit(path, number=None, **fields):
        query = f"?no=SIP-{number}" if number else ""
        return client.post(path + query, data={"csrf_token": token, **fields})

    return submit


def dataset(response):
    assert response.status_code == 200
    return re.search(r'data-testid="dataset">([a-f0-9]+)<', response.text)[1]


@pytest.mark.parametrize("count", [20, 200, 1000])
def test_dataset_identity_and_reset(client, post, count):
    original = dataset(client.get("/siparisler"))
    result = post("/demo/sifirla", count=count)
    updated = dataset(result)
    assert updated != original
    assert result.text.count('data-testid="order-row"') == count
    assert result.text.count('data-testid="order-link"') == count
    bank = client.get("/banka")
    assert bank.text.count('data-testid="movement"') == count // 20 * 3
    assert dataset(bank) == updated
    for page in ("magaza", "erp", "kargo"):
        assert dataset(client.get(f"/{page}?no=SIP-{1000 + count}")) == updated
    assert post("/erp/fatura", 1001).status_code == 403


def test_seed_expands_an_existing_single_order_without_replacing_it(client, post):
    from simulation import demo
    from simulation.db import Invoice, Movement, Order, Session, Stock

    assert post("/erp/fatura", 1001).status_code == 200
    assert post("/magaza/hazir", 1001).status_code == 200
    with Session.begin() as db:
        first, stock, invoice = demo.current(db)
        original = first.scenario, stock.available, invoice.issued_at
        db.execute(delete(Movement))
        db.execute(delete(Invoice).where(Invoice.order_number != first.number))
        db.execute(delete(Stock).where(Stock.sku != first.sku))
        db.execute(delete(Order).where(Order.number != first.number))
    demo.initialize()
    with Session() as db:
        first, stock, invoice = demo.current(db)
        assert first.ready
        assert (first.scenario, stock.available, invoice.issued_at) == original
        assert db.scalar(select(func.count()).select_from(Order)) == 20
        assert db.scalar(select(func.count(func.distinct(Order.scenario)))) == 1


def test_demo_batch_and_label(client, post):
    from simulation.db import Invoice, Session, Shipment

    with Session() as db:
        assert db.scalars(select(Invoice.number)).all() == ["FAT-1008"]
    assert post("/magaza/odeme", 1004, movement="HV-1004").status_code == 200
    assert post("/erp/iptal", 1002).status_code == 200
    assert post("/erp/transfer", 1007).status_code == 200
    for number in (1001, 1004, 1008, 1010, 1011, *range(1014, 1021)):
        for path in ("/erp/fatura", "/magaza/hazir", "/kargo/gonder"):
            result = post(path, number)
            assert result.status_code == 200, (number, path)
        assert f'data-testid="tracking">KRG-{number}<' in result.text
    assert post("/kargo/gonder", 1001).status_code == 200
    assert "TR-1007" in post("/erp/transfer", 1007).text
    assert "İptal edildi" in post("/erp/iptal", 1002).text
    for _ in range(2):
        label = client.get("/kargo/etiket?no=SIP-1001")
        assert label.headers["content-type"] == "application/pdf"
        assert label.content.startswith(b"%PDF-")
    with Session() as db:
        assert db.scalar(select(func.count()).select_from(Invoice)) == 12
        assert db.scalar(select(func.count()).select_from(Shipment)) == 12


def test_rules_are_enforced_even_without_visible_buttons(client, post):
    assert client.get("/erp?no=SIP-0000").status_code == 404
    assert client.get("/kargo/etiket?no=SIP-1001").status_code == 404
    assert post("/demo/sifirla", count=19).status_code == 409
    assert post("/kargo/gonder", 1001).status_code == 409
    assert post("/erp/transfer", 1006).status_code == 409
    assert post("/erp/iptal", 1009).status_code == 409
    for number in (1002, 1003, 1004, 1005, 1006, 1007, 1009, 1012, 1013):
        assert post("/erp/fatura", number).status_code == 409
    assert post("/magaza/odeme", 1009, movement="HV-1009").status_code == 409
    assert post("/magaza/odeme", 1005, movement="HV-1004").status_code == 409
    assert "72 saat doldu" in client.get("/magaza?no=SIP-1003").text


def test_payment_reference_can_only_be_used_once(client, post):
    def match(number):
        return post("/magaza/odeme", number, movement="HV-1005")

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(match, [1005, 1013]))
    assert sorted(r.status_code for r in responses) == [200, 409]
    winner = (1005, 1013)[next(i for i, r in enumerate(responses) if r.status_code == 200)]
    assert f'data-testid="matched">SIP-{winner}<' in client.get("/banka").text
    assert match(winner).status_code == 200


@pytest.mark.parametrize("sender", ["ECE ORNEK", "  ece   örnek ", unicodedata.normalize("NFD", "Ece Örnek")])
def test_bank_spelling_of_the_same_name_is_accepted(client, post, sender):
    from simulation.db import Movement, Session

    with Session.begin() as db:
        db.get(Movement, "HV-1004").sender = sender
    assert post("/magaza/odeme", 1004, movement="HV-1004").status_code == 200
    assert 'data-testid="payment">Ödendi<' in client.get("/magaza?no=SIP-1004").text


@pytest.mark.parametrize("field,value", [("order_no", "SIP-1003"), ("sender", "Yanlış Kişi"), ("sender", "ECE ORNEKLER")])
def test_correct_amount_alone_does_not_authorize_payment(client, post, field, value):
    from simulation.db import Movement, Session

    with Session.begin() as db:
        setattr(db.get(Movement, "HV-1004"), field, value)
    assert post("/magaza/odeme", 1004, movement="HV-1004").status_code == 409
    assert 'data-testid="payment">Bekliyor<' in client.get("/magaza?no=SIP-1004").text
