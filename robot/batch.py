import re
import unicodedata
from dataclasses import dataclass

from .workflow import InsufficientStock, check_screen, navigate, process_order, require

def name_key(name):
    # Bank statements often drop accents and change case: "ECE ORNEK" for "Ece Örnek", "KAMIL" for "Kâmil".
    plain = unicodedata.normalize("NFKD", name.replace("ı", "i"))
    return " ".join("".join(c for c in plain if not unicodedata.combining(c)).casefold().split())


@dataclass(frozen=True)
class Outcome:
    status: str
    message: str
    invoice: str | None = None
    tracking: str | None = None
    carrier: str | None = None
    movement: str | None = None
    candidates: tuple[str, ...] = ()
    overdue: bool = False
    cause: str | None = None


def rows(page, row, fields):
    # Take one consistent snapshot of the rendered table, even for 1,000 rows.
    return page.get_by_test_id(row).evaluate_all("""
        (rows, fields) => rows.map(row => Object.fromEntries(fields.map(field =>
          [field, row.querySelector('[data-testid="' + field + '"]').innerText.trim()])))
    """, fields.split())


class Batch:
    def __init__(self, page, origin, expected=None):
        self.page = page
        self.origin = origin
        page.set_default_timeout(8000)
        page.goto(origin + "/siparisler")
        check_screen(page, expected)
        self.dataset = self.read("dataset")
        data = rows(page, "order-row", "order-link customer amount payment order-state")
        self.orders = {r["order-link"]: r for r in data}
        require(self.dataset and data and len(self.orders) == len(data) and
                all(re.fullmatch(r"SIP-[0-9]{4}", n) for n in self.orders),
                "Sipariş listesi eksik veya tekrarlı.")
        page.goto(origin + "/banka")
        check_screen(page, self.dataset)
        self.movements = rows(page, "movement", "ref sender amount order-no matched")

    def read(self, field):
        return self.page.get_by_test_id(field).inner_text().strip()

    def open(self, panel, number):
        self.page.goto(f"{self.origin}/{panel}?no={number}")
        check_screen(self.page, self.dataset, number)

    def submit(self, action, number):
        button = self.page.get_by_role("button", name=action, exact=True)
        require(button.is_visible(), f"{action} işlemi kullanılamıyor.")
        navigate(self.page, button)
        check_screen(self.page, self.dataset, number)

    def cancel(self, number, order):
        if order["order-state"] == "İptal onayında":
            return Outcome("waiting", "İptal onayı bekleniyor.")
        require(order["order-state"] == "İptal", "Sipariş durumu tanınmadı.")
        if order["payment"] == "Ödendi" or any(m["order-no"] == number for m in self.movements):
            return Outcome("review", "İptal edilen siparişe ödeme geldi. İade için personel kararı gerekiyor.",
                           cause="cancellation")
        self.open("erp", number)
        if self.read("cancel-status") == "Açık":
            self.submit("İptali kaydet", number)
        require(self.read("cancel-status") == "İptal edildi", "ERP iptali doğrulanamadı.")
        return Outcome("cancelled", "ERP iptali doğrulandı.")

    @staticmethod
    def matches(movement, number, order, loose=False):
        if movement["amount"] != order["amount"]:
            return False
        if movement["order-no"] != "—":
            return movement["order-no"] == number
        if loose:
            return name_key(movement["sender"]) == name_key(order["customer"])
        return movement["sender"] == order["customer"]

    def candidates(self, entry, loose, rejected=frozenset()):
        # rejected holds (order, movement) pairs the operator ruled out.
        return tuple(n for n, o in self.orders.items()
                     if o["order-state"] == "Aktif" and o["payment"] == "Bekliyor"
                     and (n, entry["ref"]) not in rejected and self.matches(entry, n, o, loose))

    def payment(self, number, order, approved_ref, report, rejected=frozenset()):
        self.open("magaza", number)
        require(self.read("order-state") == "Aktif" and self.read("customer") == order["customer"]
                and self.read("total") == order["amount"],
                "Sipariş bilgileri değişti.", "mismatch")
        if self.read("payment") == "Ödendi":
            return
        unmatched = [m for m in self.movements if m["matched"] == "—" and (number, m["ref"]) not in rejected]
        hours = int(self.read("hours"))
        late = f"Gecikmiş havale · {hours} saat · {order['customer']} · {order['amount']}" if hours >= 72 else ""

        def flag(message):
            return f"{late} · {message}" if late else message

        # A spelling difference is never approved automatically. The operator confirms the receipt first.
        loose = bool(approved_ref)
        matches = [m for m in unmatched if self.matches(m, number, order, loose)]
        if approved_ref:
            matches = [m for m in matches if m["ref"] == approved_ref]
            require(len(matches) == 1, "Onaylanan banka hareketi artık uygun değil.", "payment")
        if not matches:
            # A movement that exactly fits another waiting order belongs to that order.
            near = [m for m in unmatched if self.matches(m, number, order, loose=True)
                    and not self.candidates(m, False, rejected)]
            if near:
                require(len(near) == 1, "Birden fazla banka hareketi bulundu.", "payment")
                entry = near[0]
                return Outcome("review", flag(f"Gönderen adı farklı yazılmış · {entry['sender']} · "
                               f"{entry['amount']}. Dekontu personel onaylamalı."), movement=entry["ref"],
                               cause="payment", candidates=self.candidates(entry, True, rejected),
                               overdue=bool(late))
            if late:
                return Outcome("waiting", late, overdue=True)
            return Outcome("waiting", "Banka havalesi bekleniyor.")
        require(len(matches) == 1, "Birden fazla banka hareketi bulundu.", "payment")
        entry = matches[0]
        candidates = self.candidates(entry, loose, rejected)
        if len(candidates) > 1 and not approved_ref:
            return Outcome("review", flag(f"{entry['sender']} · {entry['amount']} için birden fazla sipariş var."),
                           movement=entry["ref"], candidates=candidates, cause="payment", overdue=bool(late))
        require(number in candidates, "Banka hareketi siparişle uyuşmuyor.", "payment")
        self.page.get_by_label("Hareket no").fill(entry["ref"])
        self.submit("Ödemeyi onayla", number)
        require(self.read("payment") == "Ödendi", "Havale doğrulanamadı.")
        entry["matched"] = number
        report(f"Banka · {entry['ref']} eşleşti. Ödeme onaylandı.")

    def transfer(self, number):
        transfer = self.page.get_by_test_id("transfer")
        if not transfer.is_visible():
            if not self.page.get_by_role("button", name="Transfer iste").is_visible():
                return Outcome("review", "Depo ve mağaza stoğu yetersiz. Ürün siparişte korundu.", cause="stock")
            self.submit("Transfer iste", number)
        require(transfer.is_visible(), "Transfer talebi doğrulanamadı.")
        return Outcome("waiting", f"{self.read('transfer')} · Mağazadan depoya transfer bekleniyor.")

    def process(self, number, report, after_invoice=None, approved_ref=None, rejected=frozenset()):
        order = self.orders[number]
        if order["order-state"] != "Aktif":
            return self.cancel(number, order)
        if order["payment"] != "Ödendi":
            result = self.payment(number, order, approved_ref, report, rejected)
            if result:
                return result
        try:
            ready = process_order(self.page, self.origin, report, number=number,
                                  dataset=self.dataset, after_invoice=after_invoice)
        except InsufficientStock:
            return self.transfer(number)
        self.open("kargo", number)
        require(self.read("invoice") == ready.invoice_number, "Gönderinin faturası ERP ile uyuşmuyor.", "mismatch")
        tracking = self.page.get_by_test_id("tracking")
        if not tracking.is_visible():
            self.submit("Gönderi oluştur", number)
        require(tracking.is_visible() and self.page.get_by_test_id("label").is_visible(),
                "Takip numarası veya etiket bulunamadı.")
        code, carrier = self.read("tracking"), self.read("carrier")
        require(code and carrier, "Kargo kaydı eksik.")
        return Outcome("shipped", f"{carrier} · {code} · Etiket hazır.", ready.invoice_number, code, carrier)
