import re
from collections.abc import Callable
from dataclasses import dataclass

from playwright.sync_api import Locator, Page

ORDER = "SIP-1001"


class ReviewRequired(Exception):
    """A person needs to check this order before the next action."""

    # Business causes: payment, stock, address, cancellation, mismatch.
    # "screen" means the robot could not read or verify the page.
    cause = "screen"

    def __init__(self, reason: str, cause: str | None = None):
        super().__init__(reason)
        if cause:
            self.cause = cause


class InsufficientStock(ReviewRequired):
    cause = "stock"


class DatasetChanged(Exception):
    pass


@dataclass(frozen=True)
class Result:
    invoice_number: str
    remaining_stock: int
    outcome: str


def require(condition: bool, reason: str, cause: str | None = None) -> None:
    if not condition:
        raise ReviewRequired(reason, cause)


def text(page: Page, testid: str) -> str:
    # The robot reads data-testid fields and roles only, never styling classes.
    return page.get_by_test_id(testid).inner_text().strip()


def navigate(page: Page, control: Locator) -> None:
    # Both forms redirect to the current URL, so a URL match alone can see the old page.
    with page.expect_event("load"):
        control.click()


def check_screen(page: Page, dataset: str | None, number: str | None = None) -> None:
    if dataset and page.get_by_test_id("dataset").inner_text() != dataset:
        raise DatasetChanged("Veri seti değişti. Güncel listeyle yeni çalışma başlatın.")
    alert = page.get_by_role("alert")
    if alert.is_visible():
        # The target system refused the action, so its records differ from what the robot read.
        raise ReviewRequired(alert.inner_text(), "mismatch")
    require(page.get_by_text("Simülasyon", exact=True).is_visible(), "Simülasyon ekranı doğrulanamadı.")
    if number:
        require(text(page, "order-number") == number, "Sipariş numarası değişti.")


def check_panel(page: Page, title: str, number: str, dataset: str | None) -> None:
    check_screen(page, dataset, number)
    require(page.get_by_test_id("order-state").inner_text() == "Aktif", "Sipariş artık aktif değil.", "cancellation")
    require(page.get_by_role("heading", name=title, exact=True).is_visible(), "Beklenen panel açılmadı.")
    require(page.get_by_text("Ödeme alındı", exact=True).is_visible(), "Ödeme doğrulanmadı.", "payment")
    address = text(page, "address")
    require(bool(address) and address != "Adres eksik", "Teslimat adresi eksik.", "address")


@dataclass(frozen=True)
class Item:
    sku: str
    variant: str
    quantity: int
    total: str


def read_item(page: Page) -> Item:
    sku, variant, total = text(page, "sku"), text(page, "variant"), text(page, "total")
    match = re.search(r"· (\d+) adet$", variant)
    require(bool(sku and match and int(match[1]) > 0), "Ürün veya adet doğrulanamadı.")
    require(text(page, "payment-note") in {f"Kredi kartı · {total}", f"Havale · {total}"},
            "Ödeme ile sipariş tutarı farklı.", "payment")
    return Item(sku, variant, int(match[1]), total)


def read_stock(page: Page, label: str) -> int:
    note = page.get_by_test_id("stock")
    require(note.count() == 1 and note.is_visible(), "Stok bilgisi bulunamadı.")
    match = re.fullmatch(rf"{label} · (\d+) adet", note.inner_text())
    require(match is not None, "Stok miktarı okunamadı.")
    return int(match[1])


def read_invoice(page: Page, item: Item) -> str | None:
    if page.get_by_text("Fatura bekleniyor", exact=True).is_visible():
        return None
    record = page.get_by_test_id("invoice-record")
    require(record.count() == 1 and record.is_visible(), "Fatura durumu belirsiz.")
    fields = record.inner_text().split(" · ")
    require(len(fields) == 3 and bool(fields[0]) and fields[1] == item.total,
            "Fatura numarası veya tutarı doğrulanamadı.", "mismatch")
    detail = text(page, "invoice-line")
    require(detail == f"Fatura kalemi · {item.sku} · {item.quantity} adet",
            "Faturadaki ürün veya adet siparişle uyuşmuyor.", "mismatch")
    return fields[0]


def process_order(page: Page, base_url: str, report: Callable[[str], None] = print, *,
                  number=ORDER, dataset=None, after_invoice=None) -> Result:
    page.set_default_timeout(8000)
    page.goto(f"{base_url}/magaza?no={number}" if dataset else f"{base_url}/magaza")
    check_panel(page, "Sipariş süreci", number, dataset)
    item = read_item(page)
    original = read_invoice(page, item)
    report(f"{number} · {item.variant} · {item.total} · Ödeme ve adres uygun.")

    navigate(page, page.get_by_role("link", name="ERP", exact=True))
    check_panel(page, "Fatura kontrolü", number, dataset)
    require(read_item(page) == item, "ERP ve mağaza siparişi farklı.", "mismatch")
    invoice = read_invoice(page, item)
    require(original == invoice, "Panellerde farklı fatura bilgileri var.", "mismatch")
    before = None
    if invoice is None:
        before = read_stock(page, "Depo stoğu")
        if before < item.quantity:
            raise InsufficientStock("Depo stoğu yetersiz.")
        report(f"ERP · {item.sku} · Depoda {before} adet. Fatura oluşturuluyor.")
        navigate(page, page.get_by_role("button", name="Fatura Oluştur", exact=True))
        check_panel(page, "Fatura kontrolü", number, dataset)
        require(read_item(page) == item, "Fatura sırasında sipariş değişti.", "mismatch")
        invoice = read_invoice(page, item)
        require(invoice is not None, "Fatura kaydı doğrulanamadı.")
    else:
        report(f"ERP · Mevcut {invoice} kullanılacak. Yeniden fatura kesilmiyor.")

    remaining = read_stock(page, "Kalan stok")
    if before is not None:
        require(remaining == before - item.quantity, "Stok düşümü beklenen miktarla uyuşmuyor.", "mismatch")
    report(f"ERP · {invoice} doğrulandı. Kalan stok {remaining} adet.")
    if after_invoice:
        after_invoice(invoice)

    navigate(page, page.get_by_role("link", name="Mağazaya dön", exact=True))
    verify_shop(page, item, invoice, remaining, number, dataset)
    status = page.get_by_test_id("status")
    if status.inner_text() == "Kargo Hazır":
        report("Mağaza · Sipariş zaten kargoya hazır. Yeni işlem yapılmadı.")
        return Result(invoice, remaining, "already_ready")

    require(status.inner_text() == "Hazırlanıyor", "Sipariş işleme uygun değil.")
    report("Mağaza · Kargo hazırlığı tamamlanıyor.")
    navigate(page, page.get_by_role("button", name="Kargo Hazır Yap", exact=True))
    verify_shop(page, item, invoice, remaining, number, dataset)
    require(status.inner_text() == "Kargo Hazır", "Kargo durumu doğrulanamadı.")
    report("Mağaza · Kargo Hazır durumu doğrulandı.")
    return Result(invoice, remaining, "completed")


def verify_shop(page: Page, item: Item, invoice: str, remaining: int, number, dataset) -> None:
    check_panel(page, "Sipariş süreci", number, dataset)
    require(read_item(page) == item and read_invoice(page, item) == invoice,
            "Mağaza ekranındaki sipariş veya fatura değişti.", "mismatch")
    require(read_stock(page, "Kalan stok") == remaining, "Mağaza ve ERP stoğu farklı.", "mismatch")
