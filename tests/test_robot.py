import re
import socket
from threading import Thread
from time import monotonic, sleep
from urllib.parse import urlsplit

import pytest
import uvicorn
from playwright.sync_api import sync_playwright

from robot.workflow import ReviewRequired, process_order


@pytest.fixture(scope="module")
def base_url(application):
    # The client fixture owns the application lifespan and resets each scenario.
    server = uvicorn.Server(uvicorn.Config(application, lifespan="off", log_level="warning"))
    with socket.create_server(("127.0.0.1", 0)) as listener:
        address, port = listener.getsockname()
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = monotonic() + 10
            while not server.started:
                if not thread.is_alive() or monotonic() >= deadline:
                    pytest.fail("Uvicorn test sunucusu başlatılamadı.")
                sleep(0.01)
            yield f"http://{address}:{port}"
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            assert not thread.is_alive(), "Uvicorn test sunucusu kapanmadı."


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as driver:
        chromium = driver.chromium.launch()
        try:
            yield chromium
        finally:
            chromium.close()


@pytest.fixture
def page(browser, client):
    context = browser.new_context(locale="tr-TR")
    try:
        yield context.new_page()
    finally:
        context.close()


@pytest.fixture
def posts(page):
    paths = []

    def capture(request):
        if request.method == "POST":
            paths.append(urlsplit(request.url).path)

    page.on("request", capture)
    return paths


def state():
    from simulation import demo
    from simulation.db import Session

    with Session() as db:
        order, stock, invoice = demo.current(db)
        return (
            stock.available,
            order.ready,
            invoice.number if invoice else None,
            invoice.total if invoice else None,
        )


@pytest.fixture
def invoiced(client):
    from simulation import demo
    from simulation.db import Session

    with Session.begin() as db:
        demo.issue(db, *demo.current(db, locked=True))
    assert state() == (14, False, "FAT-1001", 850)


def test_process_order_once_and_skip_repeat(page, base_url, posts):
    assert state() == (15, False, None, None)
    result = process_order(page, base_url)
    assert result.outcome == "completed"
    assert (result.invoice_number, result.remaining_stock) == ("FAT-1001", 14)
    assert posts == ["/erp/fatura", "/magaza/hazir"]
    assert state() == (14, True, "FAT-1001", 850)

    posts.clear()
    repeat = process_order(page, base_url)
    assert repeat.outcome == "already_ready"
    assert (repeat.invoice_number, repeat.remaining_stock) == ("FAT-1001", 14)
    assert posts == []
    assert state() == (14, True, "FAT-1001", 850)


def test_existing_invoice_only_needs_shipping_status(page, base_url, posts, invoiced):
    result = process_order(page, base_url)
    assert result.outcome == "completed"
    assert (result.invoice_number, result.remaining_stock) == ("FAT-1001", 14)
    assert posts == ["/magaza/hazir"]
    assert state() == (14, True, "FAT-1001", 850)


@pytest.mark.parametrize("block,reason", [
    ("payment", "Ödeme doğrulanmadı"),
    ("address", "Teslimat adresi eksik"),
    ("stock", "Depo stoğu yetersiz"),
])
def test_ineligible_order_stops_before_writing(page, base_url, posts, block, reason):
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
    with pytest.raises(ReviewRequired, match=reason):
        process_order(page, base_url)
    assert posts == []
    assert state() == before


def test_mismatched_invoice_stops_before_shipping(page, base_url, posts, invoiced):
    from simulation import demo
    from simulation.db import Session

    with Session.begin() as db:
        _, _, invoice = demo.current(db, locked=True)
        invoice.total = 849

    with pytest.raises(ReviewRequired, match="tutarı doğrulanamadı"):
        process_order(page, base_url)
    assert posts == []
    assert state() == (14, False, "FAT-1001", 849)


def test_wrong_invoice_quantity(page, base_url, posts, invoiced):
    from simulation import demo
    from simulation.db import Session

    with Session.begin() as db:
        _, _, invoice = demo.current(db, locked=True)
        invoice.quantity = 2

    with pytest.raises(ReviewRequired, match="Faturadaki ürün veya adet"):
        process_order(page, base_url)
    assert posts == []
    assert state() == (14, False, "FAT-1001", 850)


def test_wrong_order_number_stops_before_writing(page, base_url, posts, monkeypatch):
    from simulation import demo

    monkeypatch.setattr(demo, "NUMBER", "SIP-1999")
    demo.initialize()
    with pytest.raises(ReviewRequired, match="Sipariş numarası değişti"):
        process_order(page, base_url)
    assert posts == []
    assert state() == (15, False, None, None)


def test_robot_does_not_depend_on_styling_classes(page, base_url, posts):
    pages = []

    def unstyled(route):
        if route.request.resource_type != "document":
            return route.continue_()
        # Fetching follows the redirect after a form, so every screen the robot reads is unstyled.
        response = route.fetch()
        pages.append(response.url)
        route.fulfill(response=response, body=re.sub(r'\sclass="[^"]*"', "", response.text()))

    page.route(lambda url: "/static/" not in url, unstyled)
    result = process_order(page, base_url, lambda _: None)
    assert result.outcome == "completed"
    assert posts == ["/erp/fatura", "/magaza/hazir"]
    assert len(pages) == 5 and 'class="' not in page.content()
